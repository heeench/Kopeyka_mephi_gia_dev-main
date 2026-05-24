"""Backward-compatible shim for the canonical generation gateway package."""

from app.services.generation.gateway import GenerationDispatchPayload, GenerationGateway, build_generation_gateway

__all__ = [
    "GenerationDispatchPayload",
    "GenerationGateway",
    "build_generation_gateway",
]
