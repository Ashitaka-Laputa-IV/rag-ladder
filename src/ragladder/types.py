"""Serializable result contracts."""

from __future__ import annotations

from typing import TypedDict


class Retrieved(TypedDict):
    chunk_id: str
    score: float | None


class Cost(TypedDict):
    tokens_in: int
    tokens_out: int
    llm_calls: int
    embedding_calls: int
    retrieval_ms: int
    generation_ms: int


class AnswerResult(TypedDict):
    method: str
    question: str
    answer: str
    cited_chunk_ids: list[str]
    retrieved: list[Retrieved]
    cost: Cost
