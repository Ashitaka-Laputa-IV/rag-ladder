"""Pipelines registry: one entry per paradigm."""

from .base import Pipeline
from .m1 import M1Pipeline

PIPELINES: dict[str, type[M1Pipeline]] = {
    "m1": M1Pipeline,
}

__all__ = ["M1Pipeline", "PIPELINES", "Pipeline"]
