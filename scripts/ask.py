"""Ask questions with a chosen pipeline and write answers as JSONL.

    python -m scripts.ask
    python -m scripts.ask --method m1 --limit 1
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv

from ragladder.embeddings import build_embeddings
from ragladder.llm import build_llm
from ragladder.pipelines.base import Pipeline
from ragladder.pipelines.m1 import M1Pipeline
from ragladder.prompts import load_prompt
from ragladder.retrievers.dense import DenseRetriever
from ragladder.stores.chroma import get_or_create_store

from . import params

load_dotenv()

BUILDERS = {
    "m1": lambda: _build_m1(),
}


def _embeddings():
    return build_embeddings(model=params.EMBED_MODEL,
                            base_url=params.EMBED_BASE_URL,
                            api_key=os.environ.get("SILICONFLOW_API_KEY", ""),
                            batch_size=params.EMBED_BATCH_SIZE)


def _llm():
    return build_llm(model=params.LLM_MODEL,
                     base_url=params.LLM_BASE_URL,
                     api_key=os.environ.get("OPENCODE_GO_API_KEY", ""),
                     max_output_tokens=params.LLM_MAX_OUTPUT_TOKENS,
                     timeout=params.LLM_TIMEOUT_SECONDS,
                     max_retries=params.LLM_MAX_RETRIES,
                     session_id=os.environ.get("OPENCODE_SESSION_ID") or None)


def _build_m1() -> M1Pipeline:
    store = get_or_create_store(params.PERSIST_DIR, params.COLLECTION, _embeddings(),
                                space=params.CHROMA_SPACE)
    system_prompt, user_prompt = load_prompt(params.PROMPT_NAME)
    return M1Pipeline(DenseRetriever(store, params.TOP_K), _llm(),
                      system_prompt=system_prompt, user_prompt=user_prompt,
                      budget=params.MAX_CONTEXT_TOKENS, encoding=params.ENCODING)


def build_pipeline(method: str) -> Pipeline:
    try:
        return BUILDERS[method]()
    except KeyError:
        raise SystemExit(f"unknown method: {method}") from None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", default="m1", choices=sorted(BUILDERS))
    ap.add_argument("--queries", type=Path, default=params.QUERIES_PATH)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--qid", default=None)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    if not args.queries.exists():
        print(f"missing {args.queries}", file=sys.stderr)
        return 2

    queries = [json.loads(line) for line in args.queries.read_text(encoding="utf-8").splitlines()
               if line.strip()]
    if args.qid:
        queries = [q for q in queries if q["qid"] == args.qid]
        if not queries:
            print(f"qid not found: {args.qid}", file=sys.stderr)
            return 2
    if args.limit:
        queries = queries[: args.limit]

    out = args.out or (params.RESULTS_DIR / f"{args.method}_answers.jsonl")
    pipeline = build_pipeline(args.method)

    def run(item: dict) -> dict:
        try:
            result = pipeline.answer(item["question"])
        except Exception as exc:  # noqa: BLE001 - one bad question must not stop the batch
            return {"qid": item["qid"], "method": args.method,
                    "error": f"{type(exc).__name__}: {exc}"}
        return {"qid": item["qid"], **result}

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(run, queries))

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as f:
        for row in results:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    ok = sum(1 for r in results if "error" not in r)
    tokens_in = sum(r.get("cost", {}).get("tokens_in", 0) for r in results)
    tokens_out = sum(r.get("cost", {}).get("tokens_out", 0) for r in results)
    cost = tokens_in * params.PRICE_INPUT_PER_TOKEN + tokens_out * params.PRICE_OUTPUT_PER_TOKEN
    print(f"answered {ok}/{len(results)}  tokens {tokens_in:,}+{tokens_out:,}  cost ${cost:.4f}")
    print(f"wrote {out}")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
