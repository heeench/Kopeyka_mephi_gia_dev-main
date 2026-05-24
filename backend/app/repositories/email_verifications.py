"""Email verification token repository."""
from __future__ import annotations


class EmailVerificationRepository:
    def __init__(self, cursor) -> None:
        self.cursor = cursor

    def create(self, payload: dict) -> None:
        self.cursor.execute(
            """
            INSERT INTO email_verification_tokens (id, account_id, token_hash, expires_at, used_at, failed_attempts, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                payload["id"],
                payload["account_id"],
                payload["token_hash"],
                payload["expires_at"],
                payload["used_at"],
                payload["failed_attempts"],
                payload["created_at"],
            ),
        )

    def invalidate_active(self, account_id: str) -> None:
        self.cursor.execute(
            """
            UPDATE email_verification_tokens
            SET used_at = NOW()
            WHERE account_id=%s AND used_at IS NULL AND expires_at >= NOW()
            """,
            (account_id,),
        )

    def get_latest_active(self, account_id: str) -> dict | None:
        self.cursor.execute(
            """
            SELECT *
            FROM email_verification_tokens
            WHERE account_id=%s AND used_at IS NULL AND expires_at >= NOW()
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (account_id,),
        )
        return self.cursor.fetchone()

    def increment_failed_attempts(self, token_id: str) -> int:
        self.cursor.execute(
            """
            UPDATE email_verification_tokens
            SET failed_attempts = failed_attempts + 1
            WHERE id=%s
            RETURNING failed_attempts
            """,
            (token_id,),
        )
        row = self.cursor.fetchone()
        return int(row["failed_attempts"])

    def mark_used(self, token_id: str) -> None:
        self.cursor.execute("UPDATE email_verification_tokens SET used_at=NOW() WHERE id=%s", (token_id,))
