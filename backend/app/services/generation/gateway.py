"""In-process gateway that dispatches to the local FLUX.2 Dev provider."""
from __future__ import annotations

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class GenerationDispatchPayload:
    generation_id: str
    account_id: str
    client_id: str
    prompt: str
    photo_urls: list[str]
    options: dict
    attempts: int
    retry_of: str | None


class GenerationGateway:
    """In-process gateway for the local generation engine."""

    def dispatch_generation(self, payload: GenerationDispatchPayload) -> None:
        logger.info(
            "Generation dispatched: generation_id=%s account_id=%s client_id=%s attempts=%s",
            payload.generation_id,
            payload.account_id,
            payload.client_id,
            payload.attempts,
        )


def build_generation_gateway(settings=None) -> GenerationGateway:
    return GenerationGateway()
