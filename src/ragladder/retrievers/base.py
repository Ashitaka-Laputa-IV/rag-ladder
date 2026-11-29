"""Retrieval contracts shared by every paradigm."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from langchain_core.documents import Document


@dataclass(frozen=True)
class Hit:
    document: Document
    score: float | None = None

    @property
    def chunk_id(self) -> str:
        return str(self.document.metadata.get("chunk_id", ""))


class Retriever(Protocol):
    def retrieve(self, question: str) -> list[Hit]: ...
