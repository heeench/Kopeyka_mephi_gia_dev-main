"""Repository helpers for external billing payments."""
from __future__ import annotations


class BillingPaymentRepository:
    def __init__(self, cursor) -> None:
        self.cursor = cursor

    def create(self, payload: dict) -> dict:
        self.cursor.execute(
            """
            INSERT INTO billing_payments (
                id, account_id, provider, provider_payment_id, status, amount_rub, currency,
                generations, plan_code, description, idempotence_key, confirmation_url, return_url,
                meta, provider_payload, provider_event, paid_at, applied_at, created_at, updated_at
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s::jsonb, %s::jsonb, %s::jsonb, %s, %s, %s, %s
            )
            RETURNING *
            """,
            (
                payload["id"],
                payload["account_id"],
                payload["provider"],
                payload.get("provider_payment_id"),
                payload["status"],
                payload["amount_rub"],
                payload.get("currency", "RUB"),
                payload["generations"],
                payload.get("plan_code"),
                payload.get("description"),
                payload["idempotence_key"],
                payload.get("confirmation_url"),
                payload.get("return_url"),
                payload["meta"],
                payload["provider_payload"],
                payload["provider_event"],
                payload.get("paid_at"),
                payload.get("applied_at"),
                payload["created_at"],
                payload["updated_at"],
            ),
        )
        return self.cursor.fetchone()

    def get(self, payment_id: str, account_id: str | None = None) -> dict | None:
        if account_id:
            self.cursor.execute(
                "SELECT * FROM billing_payments WHERE id=%s AND account_id=%s",
                (payment_id, account_id),
            )
        else:
            self.cursor.execute("SELECT * FROM billing_payments WHERE id=%s", (payment_id,))
        return self.cursor.fetchone()

    def get_by_provider_payment_id(self, provider: str, provider_payment_id: str) -> dict | None:
        self.cursor.execute(
            "SELECT * FROM billing_payments WHERE provider=%s AND provider_payment_id=%s",
            (provider, provider_payment_id),
        )
        return self.cursor.fetchone()

    def update_provider_state(
        self,
        payment_id: str,
        *,
        provider_payment_id: str | None,
        status: str,
        confirmation_url: str | None,
        provider_payload: str,
        provider_event: str | None,
        paid_at,
        updated_at,
    ) -> dict:
        self.cursor.execute(
            """
            UPDATE billing_payments
            SET provider_payment_id = COALESCE(%s, provider_payment_id),
                status = %s,
                confirmation_url = COALESCE(%s, confirmation_url),
                provider_payload = %s::jsonb,
                provider_event = COALESCE(%s::jsonb, provider_event),
                paid_at = COALESCE(%s, paid_at),
                updated_at = %s
            WHERE id=%s
            RETURNING *
            """,
            (
                provider_payment_id,
                status,
                confirmation_url,
                provider_payload,
                provider_event,
                paid_at,
                updated_at,
                payment_id,
            ),
        )
        return self.cursor.fetchone()

    def mark_applied(self, payment_id: str, applied_at, updated_at) -> dict:
        self.cursor.execute(
            """
            UPDATE billing_payments
            SET applied_at=%s, updated_at=%s
            WHERE id=%s
            RETURNING *
            """,
            (applied_at, updated_at, payment_id),
        )
        return self.cursor.fetchone()
