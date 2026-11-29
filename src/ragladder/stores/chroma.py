"""Persistent Chroma vector store."""

from __future__ import annotations

from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings


def get_or_create_store(persist_dir: Path, collection: str, embeddings: Embeddings,
                        *, space: str) -> Chroma:
    """Open the collection, creating it when missing.

    `space` only applies to a newly created collection; Chroma silently keeps
    the existing metric when the collection is already there.
    """
    return Chroma(
        collection_name=collection,
        embedding_function=embeddings,
        persist_directory=str(persist_dir),
        collection_metadata={"hnsw:space": space},
    )


def count_vectors(store: Chroma) -> int:
    """Chroma has no public count API; this is the only private access here."""
    return store._collection.count()


def add_chunks(store: Chroma, chunks: list[dict], *, batch_size: int) -> None:
    """Write chunks with `chunk_id` as the document id, in fixed-size batches."""
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start:start + batch_size]
        documents = [
            Document(
                page_content=chunk["text"],
                metadata={
                    "chunk_id": chunk["chunk_id"],
                    "doc_id": chunk["doc_id"],
                    "title": chunk["title"],
                    "theme": chunk["theme"],
                    "seq": chunk["seq"],
                },
            )
            for chunk in batch
        ]
        store.add_documents(documents, ids=[chunk["chunk_id"] for chunk in batch])
