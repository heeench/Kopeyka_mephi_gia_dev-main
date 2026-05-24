"""Billing service."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
import json
import logging
from uuid import uuid4

from app.repositories.accounts import AccountRepository
from app.repositories.billing import BillingRepository
from app.repositories.billing_payments import BillingPaymentRepository
from app.services.payment_provider import build_payment_provider
from app.services.serializers import serialize_billing_payment

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class CheckoutTarget:
    amount_rub: int
    generations: int
    plan_code: str | None
    description: str


class BillingService:
    def __init__(self, db, settings=None, provider=None) -> None:
        self.db = db
        self.settings = settings
        self.provider = provider if provider is not None else (build_payment_provider(settings) if settings else None)

    def get_plans(self) -> dict:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                return {"items": BillingRepository(cur).get_active_plans()}

    def top_up(self, account_id: str, body) -> dict:
        now = datetime.now(UTC)
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                accounts = AccountRepository(cur)
                billing = BillingRepository(cur)
                account = accounts.get_by_id(account_id)
                if not account:
                    raise ValueError(("ACCOUNT_NOT_FOUND", "Account not found", 404))
                before = int(account["balance_generations"])
                after = accounts.credit_generations(account_id, body.amount)
                billing.insert_balance_log(
                    {
                        "id": uuid4().hex,
                        "account_id": account_id,
                        "type": "top_up",
                        "amount": body.amount,
                        "balance_before": before,
                        "balance_after": after,
                        "meta": json.dumps(body.meta),
                        "delta": body.amount,
                        "reason": body.reason,
                        "created_at": now,
                    }
                )
                return {"ok": True, "remaining_generations": after}

    def get_payment(self, account_id: str, payment_id: str) -> dict:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                payment = BillingPaymentRepository(cur).get(payment_id, account_id)
                if not payment:
                    raise ValueError(("PAYMENT_NOT_FOUND", "Payment not found", 404))

        payment = self._sync_payment(payment)
        return {"payment": serialize_billing_payment(payment)}

    def create_checkout(self, account_id: str, body) -> dict:
        if not body.plan_code and body.amount and not body.generations:
            with self.db.connection() as conn:
                with conn.cursor() as cur:
                    account = AccountRepository(cur).get_by_id(account_id)
                    if not account:
                        raise ValueError(("ACCOUNT_NOT_FOUND", "Account not found", 404))
                    return {
                        "ok": True,
                        "status": "pending",
                        "checkout": {
                            "provider": "manual",
                            "amount": body.amount,
                            "reason": body.reason,
                            "meta": body.meta,
                            "return_url": body.return_url or (self.settings.billing_return_url if self.settings else None),
                        },
                    }

        if self.provider is None:
            with self.db.connection() as conn:
                with conn.cursor() as cur:
                    account = AccountRepository(cur).get_by_id(account_id)
                    if not account:
                        raise ValueError(("ACCOUNT_NOT_FOUND", "Account not found", 404))
                    return {
                        "ok": True,
                        "status": "pending",
                        "checkout": {
                            "provider": "manual",
                            "amount": body.amount,
                            "reason": body.reason,
                            "meta": body.meta,
                            "return_url": body.return_url or (self.settings.billing_return_url if self.settings else None),
                        },
                    }

        now = datetime.now(UTC)
        target, account = self._resolve_checkout_target(account_id, body)
        payment_id = uuid4().hex
        idempotence_key = uuid4().hex
        return_url = (body.return_url or (self.settings.billing_return_url if self.settings else None) or "").strip()
        if not return_url:
            raise ValueError(("RETURN_URL_REQUIRED", "Return URL is required", 422))

        metadata = dict(body.meta)
        metadata.update(
            {
                "local_payment_id": payment_id,
                "account_id": account_id,
                "generations": target.generations,
                "plan_code": target.plan_code,
            }
        )

        with self.db.connection() as conn:
            with conn.cursor() as cur:
                BillingPaymentRepository(cur).create(
                    {
                        "id": payment_id,
                        "account_id": account_id,
                        "provider": "yookassa",
                        "provider_payment_id": None,
                        "status": "pending",
                        "amount_rub": target.amount_rub,
                        "currency": "RUB",
                        "generations": target.generations,
                        "plan_code": target.plan_code,
                        "description": target.description,
                        "idempotence_key": idempotence_key,
                        "confirmation_url": None,
                        "return_url": return_url,
                        "meta": json.dumps(metadata),
                        "provider_payload": json.dumps({}),
                        "provider_event": json.dumps({}),
                        "paid_at": None,
                        "applied_at": None,
                        "created_at": now,
                        "updated_at": now,
                    }
                )

        try:
            provider_payment = self.provider.create_payment(
                amount_rub=target.amount_rub,
                description=target.description,
                return_url=return_url,
                idempotence_key=idempotence_key,
                metadata=metadata,
                )
        except RuntimeError as exc:
            logger.exception("Checkout provider error for account %s: %s", account_id, exc)
            with self.db.connection() as conn:
                with conn.cursor() as cur:
                    BillingPaymentRepository(cur).update_provider_state(
                        payment_id,
                        provider_payment_id=None,
                        status="failed",
                        confirmation_url=None,
                        provider_payload=json.dumps({"error": str(exc)}),
                        provider_event=json.dumps({"stage": "create_payment"}),
                        paid_at=None,
                        updated_at=datetime.now(UTC),
                    )
            message = "Payment provider is temporarily unavailable"
            if self.settings and self.settings.debug:
                message = str(exc)
            raise ValueError(("PAYMENT_PROVIDER_ERROR", message, 502)) from exc

        with self.db.connection() as conn:
            with conn.cursor() as cur:
                payment = BillingPaymentRepository(cur).update_provider_state(
                    payment_id,
                    provider_payment_id=provider_payment.provider_payment_id,
                    status=provider_payment.status,
                    confirmation_url=provider_payment.confirmation_url,
                    provider_payload=json.dumps(provider_payment.raw_payload),
                    provider_event=None,
                    paid_at=self._extract_paid_at(provider_payment.raw_payload),
                    updated_at=datetime.now(UTC),
                )

        return {
            "ok": True,
            "status": payment["status"],
            "checkout": serialize_billing_payment(payment),
            "account": {
                "id": account["id"],
                "remaining_generations": account["balance_generations"],
            },
        }

    def handle_yookassa_webhook(self, payload: dict) -> dict:
        provider_payment = payload.get("object") if isinstance(payload, dict) else None
        provider_payment_id = provider_payment.get("id") if isinstance(provider_payment, dict) else None
        if not provider_payment_id:
            return {"ok": True, "ignored": True}

        with self.db.connection() as conn:
            with conn.cursor() as cur:
                payment = BillingPaymentRepository(cur).get_by_provider_payment_id("yookassa", provider_payment_id)
                if not payment:
                    return {"ok": True, "ignored": True}

        if self.provider is not None:
            try:
                provider_payment = self.provider.get_payment(provider_payment_id)
            except RuntimeError:
                provider_payment = payload.get("object") if isinstance(payload, dict) else provider_payment

        payment = self._persist_provider_state(payment["id"], provider_payment, payload)
        if payment["status"] == "succeeded":
            payment = self._apply_successful_payment(payment["id"])
        return {"ok": True, "payment": serialize_billing_payment(payment)}

    def _resolve_checkout_target(self, account_id: str, body) -> tuple[CheckoutTarget, dict]:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                accounts = AccountRepository(cur)
                billing = BillingRepository(cur)
                account = accounts.get_by_id(account_id)
                if not account:
                    raise ValueError(("ACCOUNT_NOT_FOUND", "Account not found", 404))

                if body.plan_code:
                    plan = billing.get_plan(body.plan_code)
                    if not plan or not plan.get("is_active", True):
                        raise ValueError(("PLAN_NOT_FOUND", "Plan not found", 404))
                    return (
                        CheckoutTarget(
                            amount_rub=int(plan["price_rub"]),
                            generations=int(plan["included_generations"]),
                            plan_code=plan["code"],
                            description=body.description or f"{plan['name']} ({plan['included_generations']} generations)",
                        ),
                        account,
                    )

                if body.amount and body.generations:
                    return (
                        CheckoutTarget(
                            amount_rub=int(body.amount),
                            generations=int(body.generations),
                            plan_code=None,
                            description=body.description or "Generations top-up",
                        ),
                        account,
                    )

                raise ValueError(("VALIDATION_ERROR", "Provide plan_code or amount with generations", 422))

                return (
                    CheckoutTarget(
                        amount_rub=int(body.amount),
                        generations=int(body.generations),
                        plan_code=None,
                        description=body.description or "Generations top-up",
                    ),
                    account,
                )

    def _sync_payment(self, payment: dict) -> dict:
        if payment["status"] == "succeeded":
            return self._apply_successful_payment(payment["id"])
        if self.provider is None or not payment.get("provider_payment_id"):
            return payment

        try:
            provider_payment = self.provider.get_payment(payment["provider_payment_id"])
        except RuntimeError:
            return payment

        payment = self._persist_provider_state(payment["id"], provider_payment, None)
        if payment["status"] == "succeeded":
            return self._apply_successful_payment(payment["id"])
        return payment

    def _persist_provider_state(self, payment_id: str, provider_payment: dict, provider_event: dict | None) -> dict:
        status = (provider_payment.get("status") or "pending").strip().lower()
        confirmation_url = (provider_payment.get("confirmation") or {}).get("confirmation_url")
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                return BillingPaymentRepository(cur).update_provider_state(
                    payment_id,
                    provider_payment_id=provider_payment.get("id"),
                    status=status,
                    confirmation_url=confirmation_url,
                    provider_payload=json.dumps(provider_payment),
                    provider_event=json.dumps(provider_event) if provider_event is not None else None,
                    paid_at=self._extract_paid_at(provider_payment),
                    updated_at=datetime.now(UTC),
                )

    def _apply_successful_payment(self, payment_id: str) -> dict:
        now = datetime.now(UTC)
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                payments = BillingPaymentRepository(cur)
                payment = payments.get(payment_id)
                if not payment:
                    raise ValueError(("PAYMENT_NOT_FOUND", "Payment not found", 404))
                if payment.get("applied_at"):
                    return payment
                if payment["status"] != "succeeded":
                    return payment

                accounts = AccountRepository(cur)
                billing = BillingRepository(cur)
                account = accounts.get_by_id(payment["account_id"])
                if not account:
                    raise ValueError(("ACCOUNT_NOT_FOUND", "Account not found", 404))

                before = int(account["balance_generations"])
                after = accounts.credit_generations(payment["account_id"], int(payment["generations"]))
                if payment.get("plan_code"):
                    accounts.set_plan_code(payment["account_id"], payment["plan_code"])

                billing.insert_balance_log(
                    {
                        "id": uuid4().hex,
                        "account_id": payment["account_id"],
                        "type": "top_up",
                        "amount": int(payment["generations"]),
                        "balance_before": before,
                        "balance_after": after,
                        "meta": json.dumps(
                            {
                                "provider": payment["provider"],
                                "payment_id": payment["id"],
                                "provider_payment_id": payment.get("provider_payment_id"),
                                "amount_rub": payment["amount_rub"],
                                "plan_code": payment.get("plan_code"),
                            }
                        ),
                        "delta": int(payment["generations"]),
                        "reason": "payment_succeeded",
                        "created_at": now,
                    }
                )
                return payments.mark_applied(payment_id, now, now)

    @staticmethod
    def _extract_paid_at(provider_payment: dict):
        if (provider_payment.get("status") or "").strip().lower() != "succeeded":
            return None
        paid_at = provider_payment.get("captured_at") or provider_payment.get("paid_at") or provider_payment.get("created_at")
        if not paid_at:
            return datetime.now(UTC)
        try:
            return datetime.fromisoformat(paid_at.replace("Z", "+00:00"))
        except ValueError:
            return datetime.now(UTC)
