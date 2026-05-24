"""Billing repository helpers."""
from __future__ import annotations


class BillingRepository:
    def __init__(self, cursor) -> None:
        self.cursor = cursor

    def get_active_plans(self) -> list[dict]:
        self.cursor.execute(
            """
            SELECT code, name, included_generations, price_rub, overage_price_rub, is_active
            FROM plans
            WHERE is_active = TRUE
            ORDER BY included_generations ASC
            """
        )
        return self.cursor.fetchall()

    def get_plan(self, plan_code: str) -> dict | None:
        self.cursor.execute("SELECT * FROM plans WHERE code=%s", (plan_code,))
        return self.cursor.fetchone()

    def insert_balance_log(self, payload: dict) -> None:
        self.cursor.execute(
            """
            INSERT INTO balance_log (
                id, account_id, type, amount, balance_before, balance_after, meta, delta, reason, created_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s)
            """,
            (
                payload["id"],
                payload["account_id"],
                payload["type"],
                payload["amount"],
                payload["balance_before"],
                payload["balance_after"],
                payload["meta"],
                payload["delta"],
                payload["reason"],
                payload["created_at"],
            ),
        )
