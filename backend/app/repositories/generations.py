"""Generation workflow repository helpers."""
from __future__ import annotations


class GenerationRepository:
    def __init__(self, cursor) -> None:
        self.cursor = cursor

    def create(self, payload: dict) -> dict:
        self.cursor.execute(
            """
            INSERT INTO generations (
                id, account_id, client_id, photo_urls, prompt, params, result_url, thumbnail_url,
                status, error_code, error_message, retry_of, attempts, created_at, updated_at, completed_at
            )
            VALUES (%s, %s, %s, %s::jsonb, %s, %s::jsonb, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING *
            """,
            (
                payload["id"],
                payload["account_id"],
                payload["client_id"],
                payload["photo_urls"],
                payload["prompt"],
                payload["params"],
                payload["result_url"],
                payload["thumbnail_url"],
                payload["status"],
                payload["error_code"],
                payload["error_message"],
                payload["retry_of"],
                payload["attempts"],
                payload["created_at"],
                payload["updated_at"],
                payload["completed_at"],
            ),
        )
        return self.cursor.fetchone()

    def get(self, generation_id: str, account_id: str | None = None) -> dict | None:
        if account_id is None:
            self.cursor.execute("SELECT * FROM generations WHERE id=%s", (generation_id,))
        else:
            self.cursor.execute("SELECT * FROM generations WHERE id=%s AND account_id=%s", (generation_id, account_id))
        return self.cursor.fetchone()

    def update_status(
        self,
        generation_id: str,
        status: str,
        result_url: str | None,
        thumbnail_url: str | None,
        error_code: str | None,
        error_message: str | None,
        updated_at,
        completed_at,
    ) -> dict:
        self.cursor.execute(
            """
            UPDATE generations
            SET status=%s, result_url=%s, thumbnail_url=%s, error_code=%s, error_message=%s, updated_at=%s, completed_at=%s
            WHERE id=%s
            RETURNING *
            """,
            (status, result_url, thumbnail_url, error_code, error_message, updated_at, completed_at, generation_id),
        )
        return self.cursor.fetchone()

    def list_history(self, account_id: str, client_id: str, limit: int, offset: int) -> list[dict]:
        self.cursor.execute(
            """
            SELECT *
            FROM generations
            WHERE account_id=%s AND client_id=%s
            ORDER BY created_at DESC
            LIMIT %s OFFSET %s
            """,
            (account_id, client_id, limit, offset),
        )
        return self.cursor.fetchall()

    def count_history(self, account_id: str, client_id: str) -> int:
        self.cursor.execute(
            "SELECT COUNT(*) AS count FROM generations WHERE account_id=%s AND client_id=%s",
            (account_id, client_id),
        )
        return self.cursor.fetchone()["count"]
