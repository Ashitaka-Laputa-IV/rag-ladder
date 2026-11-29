"""Embedding model factory for OpenAI-compatible gateways."""

from __future__ import annotations

from langchain_openai import OpenAIEmbeddings


def build_embeddings(*, model: str, base_url: str, api_key: str,
                     batch_size: int) -> OpenAIEmbeddings:
    """bge-m3 on a third-party gateway.

    `check_embedding_ctx_length` must stay False: otherwise LangChain encodes
    the text locally and sends token ids, which non-OpenAI gateways reject.
    """
    return OpenAIEmbeddings(
        model=model,
        base_url=base_url,
        api_key=api_key,
        check_embedding_ctx_length=False,
        chunk_size=batch_size,
    )
