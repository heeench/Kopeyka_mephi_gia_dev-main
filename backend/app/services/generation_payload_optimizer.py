"""Backward-compatible shim for the canonical generation optimizer package."""

from app.services.generation.optimizer import (
    GenerationPayloadOptimizer,
    OptimizedGenerationPayload,
    SUPPORTED_ACTION_CODES,
)

__all__ = [
    "GenerationPayloadOptimizer",
    "OptimizedGenerationPayload",
    "SUPPORTED_ACTION_CODES",
]
