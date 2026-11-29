"""Prompt templates stored as markdown split by a `---` line."""

from __future__ import annotations

from pathlib import Path

DEFAULT_DIR = Path(__file__).resolve().parent
SEPARATOR = "\n---\n"


def load_prompt(name: str, directory: Path | None = None) -> tuple[str, str]:
    """Return (system, user) for the named prompt template."""
    path = (directory or DEFAULT_DIR) / f"{name}.md"
    raw = path.read_text(encoding="utf-8")
    if SEPARATOR not in raw:
        raise ValueError(f"{path} must contain a '{SEPARATOR.strip()}' separator")
    system, user = raw.split(SEPARATOR, 1)
    return system.strip(), user.strip()
