"""Generation workflow service without touching generation engine."""
from __future__ import annotations

from datetime import UTC, datetime
import json
import logging
from uuid import uuid4

from app.repositories.accounts import AccountRepository
from app.repositories.billing import BillingRepository
from app.repositories.clients import ClientRepository
from app.repositories.generations import GenerationRepository
from app.services.generation import GenerationDispatchPayload, GenerationPayloadOptimizer, build_generation_gateway
from app.services.serializers import serialize_generation

ALLOWED_STATUSES = {"pending", "processing", "success", "failed"}
ALLOWED_TRANSITIONS = {
    "pending": {"processing", "failed"},
    "processing": {"success", "failed"},
    "success": set(),
    "failed": set(),
}

logger = logging.getLogger(__name__)


class WorkflowService:
    def __init__(self, db, settings=None, gateway=None, payload_optimizer=None) -> None:
        self.db = db
        self.gateway = gateway or build_generation_gateway(settings)
        self.payload_optimizer = payload_optimizer or GenerationPayloadOptimizer()

    def create_generation(self, account_id: str, body) -> dict:
        now = datetime.now(UTC)
        optimized = self.payload_optimizer.optimize(body)
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                accounts = AccountRepository(cur)
                clients = ClientRepository(cur)
                billing = BillingRepository(cur)
                generations = GenerationRepository(cur)

                if not clients.get(body.client_id, account_id):
                    raise ValueError(("CLIENT_NOT_FOUND", "Client not found", 404))
                account = accounts.get_by_id(account_id)
                if not account:
                    raise ValueError(("ACCOUNT_NOT_FOUND", "Account not found", 404))
                if account["balance_generations"] <= 0:
                    raise ValueError(("BALANCE_EMPTY", "Insufficient generations balance", 402))

                generation = generations.create(
                    {
                        "id": uuid4().hex,
                        "account_id": account_id,
                        "client_id": body.client_id,
                        "photo_urls": json.dumps(body.photo_urls),
                        "prompt": optimized.prompt,
                        "params": json.dumps({"prompt": optimized.prompt, "options": optimized.options}),
                        "result_url": None,
                        "thumbnail_url": None,
                        "status": "pending",
                        "error_code": None,
                        "error_message": None,
                        "retry_of": None,
                        "attempts": 1,
                        "created_at": now,
                        "updated_at": now,
                        "completed_at": None,
                    }
                )
                new_balance = accounts.debit_generations(account_id, 1)
                billing.insert_balance_log(
                    {
                        "id": uuid4().hex,
                        "account_id": account_id,
                        "type": "generation_debit",
                        "amount": 1,
                        "balance_before": new_balance + 1,
                        "balance_after": new_balance,
                        "meta": json.dumps({"generation_id": generation["id"]}),
                        "delta": -1,
                        "reason": "generation_create",
                        "created_at": now,
                    }
                )
                response = {"generation": serialize_generation(generation), "remaining_generations": new_balance}
        self._dispatch_generation_safely(
            GenerationDispatchPayload(
                generation_id=response["generation"]["id"],
                account_id=account_id,
                client_id=body.client_id,
                prompt=optimized.prompt,
                photo_urls=list(body.photo_urls),
                options=dict(optimized.options),
                attempts=int(response["generation"].get("attempts", 1)),
                retry_of=None,
            )
        )
        return response

    def get_generation(self, account_id: str, generation_id: str) -> dict:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                generation = GenerationRepository(cur).get(generation_id, account_id)
                if not generation:
                    raise ValueError(("GENERATION_NOT_FOUND", "Generation not found", 404))
                return {"generation": serialize_generation(generation)}

    def retry_generation(self, account_id: str, generation_id: str) -> dict:
        now = datetime.now(UTC)
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                generations = GenerationRepository(cur)
                source = generations.get(generation_id, account_id)
                if not source:
                    raise ValueError(("GENERATION_NOT_FOUND", "Generation not found", 404))
                if source["status"] != "failed":
                    raise ValueError(("RETRY_NOT_ALLOWED", "Retry is allowed only for failed generations", 422))
                retried = generations.create(
                    {
                        "id": uuid4().hex,
                        "account_id": source["account_id"],
                        "client_id": source["client_id"],
                        "photo_urls": json.dumps(source.get("photo_urls") or []),
                        "prompt": source.get("prompt") or "",
                        "params": json.dumps(source.get("params") or {}),
                        "result_url": None,
                        "thumbnail_url": None,
                        "status": "pending",
                        "error_code": None,
                        "error_message": None,
                        "retry_of": source["id"],
                        "attempts": int(source.get("attempts", 1)) + 1,
                        "created_at": now,
                        "updated_at": now,
                        "completed_at": None,
                    }
                )
                response = {"generation": serialize_generation(retried)}
        source_params = response["generation"].get("params") or {}
        source_options = source_params.get("options", {}) if isinstance(source_params, dict) else {}
        self._dispatch_generation_safely(
            GenerationDispatchPayload(
                generation_id=response["generation"]["id"],
                account_id=account_id,
                client_id=response["generation"]["client_id"],
                prompt=response["generation"].get("prompt") or "",
                photo_urls=list(response["generation"].get("photo_urls") or []),
                options=source_options if isinstance(source_options, dict) else {},
                attempts=int(response["generation"].get("attempts", 1)),
                retry_of=response["generation"].get("retry_of"),
            )
        )
        return response

    def update_generation_status(self, generation_id: str, body) -> dict:
        now = datetime.now(UTC)
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                generations = GenerationRepository(cur)
                generation = generations.get(generation_id)
                if not generation:
                    raise ValueError(("GENERATION_NOT_FOUND", "Generation not found", 404))
                if generation["account_id"] != body.account_id:
                    raise ValueError(("GENERATION_NOT_FOUND", "Generation not found", 404))
                current = generation["status"]
                target = body.status
                if current != target and target not in ALLOWED_TRANSITIONS.get(current, set()):
                    raise ValueError(("INVALID_STATUS_TRANSITION", f"Cannot transition from {current} to {target}", 422))
                if current == target:
                    return {"generation": serialize_generation(generation)}

                result_url = generation.get("result_url")
                thumbnail_url = generation.get("thumbnail_url")
                error_code = generation.get("error_code")
                error_message = generation.get("error_message")
                completed_at = generation.get("completed_at")

                if target == "success":
                    result_url = body.result_url
                    thumbnail_url = body.thumbnail_url or generation.get("thumbnail_url")
                    error_code = None
                    error_message = None
                    completed_at = now
                elif target == "failed":
                    error_code = body.error_code or "GENERATION_FAILED"
                    error_message = body.error_message.strip()
                    completed_at = now
                else:
                    completed_at = None

                updated = generations.update_status(
                    generation_id,
                    target,
                    result_url,
                    thumbnail_url,
                    error_code,
                    error_message,
                    now,
                    completed_at,
                )
                return {"generation": serialize_generation(updated)}

    def _dispatch_generation_safely(self, payload: GenerationDispatchPayload) -> None:
        try:
            self.gateway.dispatch_generation(payload)
        except Exception as exc:  # pragma: no cover - defensive integration layer safety
            logger.exception("Generation dispatch failed for %s: %s", payload.generation_id, exc)
