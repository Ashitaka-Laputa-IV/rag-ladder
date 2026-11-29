"""Pipeline contract and context assembly."""

from __future__ import annotations

import re
from typing import Protocol

import tiktoken
from langchain_core.messages import BaseMessage

from ..retrievers.base import Hit
from ..types import AnswerResult

CITATION_RE = re.compile(r"\[(\d{1,2})\]")


class Pipeline(Protocol):
    name: str

    def answer(self, question: str) -> AnswerResult: ...


def message_text(message: BaseMessage) -> str:
    """Plain text from a chat message, whether content is a string or blocks."""
    content = message.content
    if isinstance(content, str):
        return content
    parts: list[str] = []
    for block in content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict) and isinstance(block.get("text"), str):
            parts.append(block["text"])
    return "\n".join(parts)


def build_context(hits: list[Hit], budget: int, encoding: str) -> tuple[str, list[Hit]]:
    """Number hits [1], [2]... and keep those that fit in `budget` tokens.

    Returns the text and the hits that actually made it in, so citation
    indices always map onto the returned list.
    """
    enc = tiktoken.get_encoding(encoding)
    kept: list[Hit] = []
    pieces: list[str] = []
    used = 0
    for hit in hits:
        title = hit.document.metadata.get("title", "")
        body = hit.document.page_content
        piece = f"[{len(kept) + 1}] （{title}）{body}" if title else f"[{len(kept) + 1}] {body}"
        cost = len(enc.encode(piece))
        if used + cost > budget:
            continue
        kept.append(hit)
        pieces.append(piece)
        used += cost
    return "\n\n".join(pieces), kept


def extract_citations(answer: str, hits: list[Hit]) -> list[str]:
    """Citations inside 1..len(hits) that point at a chunk id; others are dropped."""
    cited: list[str] = []
    for match in CITATION_RE.finditer(answer):
        index = int(match.group(1)) - 1
        if 0 <= index < len(hits):
            chunk_id = hits[index].chunk_id
            if chunk_id and chunk_id not in cited:
                cited.append(chunk_id)
    return cited
