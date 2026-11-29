"""M1: dense retrieval plus grounded generation."""

from __future__ import annotations

import time

from langchain_core.language_models import BaseChatModel

from ..retrievers.base import Retriever
from ..types import AnswerResult
from .base import build_context, extract_citations, message_text


class M1Pipeline:
    name = "m1"

    def __init__(self, retriever: Retriever, llm: BaseChatModel, *,
                 system_prompt: str, user_prompt: str,
                 budget: int, encoding: str) -> None:
        self._retriever = retriever
        self._llm = llm
        self._system_prompt = system_prompt
        self._user_prompt = user_prompt
        self._budget = budget
        self._encoding = encoding

    def answer(self, question: str) -> AnswerResult:
        retrieval_started = time.perf_counter()
        hits = self._retriever.retrieve(question)
        context, kept = build_context(hits, self._budget, self._encoding)
        retrieval_ms = int((time.perf_counter() - retrieval_started) * 1000)

        generation_started = time.perf_counter()
        reply = self._llm.invoke([
            ("system", self._system_prompt),
            ("user", self._user_prompt.format(question=question, context=context)),
        ])
        generation_ms = int((time.perf_counter() - generation_started) * 1000)
        text = message_text(reply)
        usage = getattr(reply, "usage_metadata", None) or {}

        return {
            "method": self.name,
            "question": question,
            "answer": text,
            "cited_chunk_ids": extract_citations(text, kept),
            "retrieved": [
                {"chunk_id": hit.chunk_id, "score": hit.score} for hit in hits
            ],
            "cost": {
                "tokens_in": int(usage.get("input_tokens", 0)),
                "tokens_out": int(usage.get("output_tokens", 0)),
                "llm_calls": 1,
                "embedding_calls": 1,
                "retrieval_ms": retrieval_ms,
                "generation_ms": generation_ms,
            },
        }
