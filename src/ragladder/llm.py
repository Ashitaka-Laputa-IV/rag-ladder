"""Chat model factory for OpenAI-compatible gateways."""

from __future__ import annotations

from langchain_openai import ChatOpenAI


def build_llm(*, model: str, base_url: str, api_key: str,
              max_output_tokens: int, timeout: float, max_retries: int,
              temperature: float = 0.0, session_id: str | None = None) -> ChatOpenAI:
    """Chat model bound to `model` on `base_url`.

    `session_id` is sent as `x-opencode-session` only when provided: the
    opencode-go gateway rejects an empty header.
    """
    headers = {"x-opencode-session": session_id} if session_id else None
    return ChatOpenAI(
        model=model,
        base_url=base_url,
        api_key=api_key,
        temperature=temperature,
        max_tokens=max_output_tokens,
        timeout=timeout,
        max_retries=max_retries,
        default_headers=headers,
    )
