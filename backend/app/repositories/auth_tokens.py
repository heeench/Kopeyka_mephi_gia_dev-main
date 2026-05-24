"""Repositories for auth token revocation and reset sessions."""
from __future__ import annotations


class AuthTokenRepository:
    def __init__(self, cursor) -> None:
        self.cursor = cursor

    def revoke_access_token(self, payload: dict) -> None:
        self.cursor.execute(
            """
            INSERT INTO revoked_access_tokens (jti, account_id, expires_at, created_at)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (jti) DO NOTHING
            """,
            (
                payload["jti"],
                payload["account_id"],
                payload["expires_at"],
                payload["created_at"],
            ),
        )

    def is_access_token_revoked(self, jti: str) -> bool:
        self.cursor.execute("SELECT 1 FROM revoked_access_tokens WHERE jti=%s LIMIT 1", (jti,))
        return self.cursor.fetchone() is not None

    def create_reset_session(self, payload: dict) -> None:
        self.cursor.execute(
            """
            INSERT INTO password_reset_sessions (id, account_id, token_hash, expires_at, used_at, created_at)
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

    def get_active_reset_session(self, token_hash: str) -> dict | None:
        self.cursor.execute(
            """
            SELECT *
            FROM password_reset_sessions
            WHERE token_hash=%s AND used_at IS NULL AND expires_at >= NOW()
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (token_hash,),
        )
        return self.cursor.fetchone()

    def mark_reset_session_used(self, session_id: str) -> None:
        self.cursor.execute("UPDATE password_reset_sessions SET used_at=NOW() WHERE id=%s", (session_id,))
