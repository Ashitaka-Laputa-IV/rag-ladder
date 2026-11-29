"""Retrievers: each paradigm exposes `retrieve(question) -> list[Hit]`."""

from .base import Hit, Retriever
from .dense import DenseRetriever

__all__ = ["DenseRetriever", "Hit", "Retriever"]
