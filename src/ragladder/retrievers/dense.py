"""Dense (vector) retrieval."""

from __future__ import annotations

from langchain_chroma import Chroma

from .base import Hit


class DenseRetriever:
    """Top-k cosine search; scores are distances, lower is closer."""

    def __init__(self, store: Chroma, k: int) -> None:
        if k <= 0:
            raise ValueError("k must be positive")
        self._store = store
        self._k = k

    def retrieve(self, question: str) -> list[Hit]:
        pairs = self._store.similarity_search_with_score(question, k=self._k)
        return [Hit(document=doc, score=float(score)) for doc, score in pairs]
