"""Build the Chroma index.

    python -m scripts.build_index
    python -m scripts.build_index --rebuild
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

from ragladder.embeddings import build_embeddings
from ragladder.stores.chroma import add_chunks, count_vectors, get_or_create_store

from . import params

load_dotenv()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chunks", type=Path, default=params.CHUNKS_PATH)
    ap.add_argument("--persist-dir", type=Path, default=params.PERSIST_DIR)
    ap.add_argument("--collection", default=params.COLLECTION)
    ap.add_argument("--rebuild", action="store_true")
    args = ap.parse_args()

    if not args.chunks.exists():
        print(f"missing {args.chunks}", file=sys.stderr)
        return 2

    chunks = [json.loads(line) for line in args.chunks.read_text(encoding="utf-8").splitlines()
              if line.strip()]
    print(f"chunks: {len(chunks)}")

    api_key = os.environ.get("SILICONFLOW_API_KEY", "").strip()
    if not api_key:
        print("missing SILICONFLOW_API_KEY", file=sys.stderr)
        return 2

    embeddings = build_embeddings(model=params.EMBED_MODEL,
                                  base_url=params.EMBED_BASE_URL,
                                  api_key=api_key,
                                  batch_size=params.EMBED_BATCH_SIZE)
    store = get_or_create_store(args.persist_dir, args.collection, embeddings,
                                space=params.CHROMA_SPACE)

    if args.rebuild:
        store.delete_collection()
        store = get_or_create_store(args.persist_dir, args.collection, embeddings,
                                    space=params.CHROMA_SPACE)
        print("rebuilt collection")
    else:
        existing = count_vectors(store)
        if existing == len(chunks):
            print(f"index already complete ({existing} vectors), nothing to do")
            return 0
        if existing:
            print(f"index has {existing} vectors but chunks has {len(chunks)}; "
                  f"rerun with --rebuild", file=sys.stderr)
            return 1

    started = time.perf_counter()
    add_chunks(store, chunks, batch_size=params.CHROMA_BATCH_SIZE)
    elapsed = time.perf_counter() - started
    final = count_vectors(store)

    print(f"indexed {final} vectors in {elapsed:.1f}s -> {args.persist_dir}")
    if final != len(chunks):
        print("vector count mismatch", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
