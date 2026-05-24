"""Password reset repository."""
from __future__ import annotations


class PasswordResetRepository:
    def __init__(self, cursor) -> None:
        self.cursor = cursor

    def create(self, payload: dict) -> None:
        self.cursor.execute(
            """
            INSERT INTO password_reset_tokens (id, account_id, token_hash, expires_at, used_at, created_at)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                payload["id"],
                payload["account_id"],
                payload["token_hash"],
                payload["expires_at"],
                payload["used_at"],
                payload["created_at"],
            ),
        )

    def invalidate_active(self, account_id: str) -> None:
        self.cursor.execute(
            """
            UPDATE password_reset_tokens
            SET used_at=NOW()
            WHERE account_id=%s AND used_at IS NULL AND expires_at >= NOW()
            """,
            (account_id,),
        )

    def get_active(self, account_id: str, token_hash: str) -> dict | None:
        self.cursor.execute(
            """
            SELECT *
            FROM password_reset_tokens
            WHERE account_id=%s AND token_hash=%s AND used_at IS NULL AND expires_at >= NOW()
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (account_id, token_hash),
        )
        return self.cursor.fetchone()

    def get_latest_active(self, account_id: str) -> dict | None:
        self.cursor.execute(
            """
            SELECT *
            FROM password_reset_tokens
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
            UPDATE password_reset_tokens
            SET failed_attempts = failed_attempts + 1
            WHERE id=%s
            RETURNING failed_attempts
            """,
            (token_id,),
        )
        row = self.cursor.fetchone()
        return int(row["failed_attempts"])

    def mark_used(self, token_id: str) -> None:
        self.cursor.execute("UPDATE password_reset_tokens SET used_at=NOW() WHERE id=%s", (token_id,))
