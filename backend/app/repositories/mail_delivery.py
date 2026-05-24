"""Mail delivery log repository."""
from __future__ import annotations


class MailDeliveryRepository:
    def __init__(self, cursor) -> None:
        self.cursor = cursor

    def create(self, payload: dict) -> None:
        self.cursor.execute(
            """
            INSERT INTO mail_delivery_log (
                id, account_id, email, message_type, status, provider, error_message, created_at, delivered_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                payload["id"],
                payload["account_id"],
                payload["email"],
                payload["message_type"],
                payload["status"],
                payload["provider"],
                payload["error_message"],
                payload["created_at"],
                payload["delivered_at"],
            ),
        )
