"""Runtime helpers for selecting the generation execution provider."""
from __future__ import annotations

from app.services.generation.providers.base import (
    GenerationExecutionPayload,
    GenerationExecutionProvider,
)
from app.services.generation.providers.flux2_provider import Flux2ExecutionProvider


_provider: Flux2ExecutionProvider | None = None


def build_generation_execution_provider(settings) -> GenerationExecutionProvider:
    """Возвращает синглтон локального FLUX.2 Dev провайдера."""
    global _provider
    if _provider is None:
        _provider = Flux2ExecutionProvider(settings).warmup()
    return _provider
