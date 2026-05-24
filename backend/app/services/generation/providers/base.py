"""Shared types for generation execution providers."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class GenerationExecutionPayload:
    generation_id: str
    account_id: str
    prompt: str
    photo_urls: list[str]
    options: dict


@dataclass(slots=True)
class GenerationExecutionResult:
    image_bgr: object


class GenerationExecutionProvider:
    def execute(self, payload: GenerationExecutionPayload) -> GenerationExecutionResult:
        raise NotImplementedError
