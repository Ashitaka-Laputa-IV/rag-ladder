"""Build data/chunks.jsonl from data/corpus.jsonl.

Business layer: owns the experiment parameters, does IO, statistics,
self-checks and manifest writing. Any failed self-check aborts before writing.

    python scripts/build_chunks.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
from collections import Counter, defaultdict
from importlib.metadata import version
from pathlib import Path

import tiktoken

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ragladder.chunking import DocumentChunker  # noqa: E402

# Experiment settings. Changing any of these invalidates gold_chunk_ids.
CHUNK_SIZE = 512
CHUNK_OVERLAP = 64
ENCODING = "cl100k_base"
DELIM = ["。", "！", "？", "；", "\n"]
INCLUDE_DELIM = "prev"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_corpus(path: Path) -> list[dict]:
    """Read JSONL docs line by line, tolerating a UTF-8 BOM."""
    with path.open("r", encoding="utf-8-sig") as f:
        return [json.loads(line) for line in f if line.strip()]


def median(values: list[int]) -> int:
    ordered = sorted(values)
    return ordered[len(ordered) // 2] if ordered else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", type=Path, default=Path("data/corpus.jsonl"))
    ap.add_argument("--out", type=Path, default=Path("data/chunks.jsonl"))
    ap.add_argument("--manifest", type=Path, default=Path("data/manifest-chunks.json"))
    args = ap.parse_args()

    if not args.corpus.exists():
        print(f"missing {args.corpus}", file=sys.stderr)
        return 2

    started = time.perf_counter()
    corpus_sha256 = sha256_file(args.corpus)
    docs = read_corpus(args.corpus)

    if not docs:
        print(f"empty corpus: {args.corpus}", file=sys.stderr)
        print("aborted: nothing written", file=sys.stderr)
        return 1

    chunker = DocumentChunker(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        encoding=ENCODING,
        delim=DELIM,
        include_delim=INCLUDE_DELIM,
    )
    encoder = tiktoken.get_encoding(ENCODING)

    rows: list[dict] = []
    per_doc: dict[str, int] = defaultdict(int)
    text_by_doc: dict[str, str] = {}
    offset_errors: list[str] = []
    uncovered: list[str] = []
    bad_starts: list[str] = []
    gaps: list[str] = []
    bad_seq: list[str] = []
    processed_docs = 0

    for doc in docs:
        text_by_doc[doc["doc_id"]] = doc["text"]
        chunks = chunker.chunk_document(doc)
        if not chunks:
            uncovered.append(doc["doc_id"])
            continue

        processed_docs += 1
        if chunks[0]["start"] != 0:
            bad_starts.append(chunks[0]["chunk_id"])
        if chunks[-1]["end"] != len(text_by_doc[doc["doc_id"]]):
            uncovered.append(doc["doc_id"])

        for position, chunk in enumerate(chunks):
            if text_by_doc[doc["doc_id"]][chunk["start"]:chunk["end"]] != chunk["text"]:
                offset_errors.append(chunk["chunk_id"])
            if chunk["seq"] != position:
                bad_seq.append(chunk["chunk_id"])

        for prev, nxt in zip(chunks, chunks[1:]):
            if prev["end"] < nxt["start"] or nxt["start"] < prev["start"]:
                gaps.append(f"{prev['chunk_id']}->{nxt['chunk_id']}")

        per_doc[doc["doc_id"]] = len(chunks)
        rows.extend(chunks)

    ids = [r["chunk_id"] for r in rows]
    duplicates = [cid for cid, n in Counter(ids).items() if n > 1]
    dup_docs = [did for did, n in Counter(d["doc_id"] for d in docs).items() if n > 1]
    oversize = [r["chunk_id"] for r in rows if r["tokens"] > CHUNK_SIZE]

    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        grouped[row["doc_id"]].append(row)
    overlaps: list[int] = []
    overlap_tokens: list[int] = []
    for doc_id, chunks in grouped.items():
        chunks.sort(key=lambda r: r["seq"])
        text = text_by_doc[doc_id]
        for prev, nxt in zip(chunks, chunks[1:]):
            char_overlap = prev["end"] - nxt["start"]
            overlaps.append(char_overlap)
            if char_overlap > 0:
                overlap_tokens.append(len(encoder.encode(text[nxt["start"]:prev["end"]])))
    overlap_hits = sum(1 for o in overlaps if o > 0)
    overlap_token_median = median(overlap_tokens)

    failures = [
        ("offset mismatches", offset_errors),
        ("uncovered docs", uncovered),
        ("oversize chunks", oversize),
        ("duplicate chunk ids", duplicates),
        ("duplicate doc ids", dup_docs),
        ("chunks not starting at 0", bad_starts),
        ("gaps or out-of-order chunks", gaps),
        ("non-contiguous chunk seq", bad_seq),
        ("processed docs != input docs", [] if processed_docs == len(docs) else
         [f"{processed_docs}/{len(docs)}"]),
    ]
    problems = [(name, items) for name, items in failures if items]

    tokens = sorted(r["tokens"] for r in rows)
    counts = sorted(per_doc.values())
    elapsed = time.perf_counter() - started

    if problems:
        for name, items in problems:
            print(f"FAILED {name}: {len(items)} (e.g. {items[:5]})", file=sys.stderr)
        print("aborted: nothing written", file=sys.stderr)
        return 1

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    manifest = {
        "corpus": str(args.corpus.resolve()),
        "corpus_sha256": corpus_sha256,
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
        "encoding": ENCODING,
        "delim": list(DELIM),
        "include_delim": INCLUDE_DELIM,
        "docs": len(docs),
        "chunks": len(rows),
        "chunks_per_doc": {"min": counts[0], "median": counts[len(counts) // 2], "max": counts[-1]},
        "tokens_per_chunk": {"min": tokens[0], "median": tokens[len(tokens) // 2], "max": tokens[-1]},
        "total_tokens": sum(tokens),
        "oversize_chunks": len(oversize),
        "offset_mismatches": len(offset_errors),
        "uncovered_docs": len(uncovered),
        "overlap_pairs": [overlap_hits, len(overlaps)],
        "overlap_tokens_median": overlap_token_median,
        "theme_chunks": dict(Counter(r["theme"] for r in rows)),
        "elapsed_sec": round(elapsed, 2),
        "python_version": platform.python_version(),
        "chonkie_version": version("chonkie"),
        "tiktoken_version": version("tiktoken"),
    }
    args.manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"docs={len(docs)}  chunks={len(rows)}  elapsed={elapsed:.2f}s")
    print(f"chunks/doc min/median/max = {counts[0]} / {counts[len(counts) // 2]} / {counts[-1]}")
    print(f"tokens/chunk min/median/max = {tokens[0]} / {tokens[len(tokens) // 2]} / {tokens[-1]}")
    print(f"total tokens = {sum(tokens):,}")
    print(f"overlap pairs = {overlap_hits}/{len(overlaps)}")
    print(f"overlap tokens median (positive pairs) = {overlap_token_median}")
    print(f"wrote {args.out} and {args.manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
