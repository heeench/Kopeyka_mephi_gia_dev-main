"""Canonical generation service package.

This package is the single integration point between workflow/business services
and any concrete image-generation provider implementation.
"""

from app.services.generation.gateway import (
    GenerationDispatchPayload,
    GenerationGateway,
    build_generation_gateway,
)
from app.services.generation.optimizer import (
    GenerationPayloadOptimizer,
    OptimizedGenerationPayload,
)

__all__ = [
    "GenerationDispatchPayload",
    "GenerationGateway",
    "GenerationPayloadOptimizer",
    "OptimizedGenerationPayload",
    "build_generation_gateway",
]
