"""Client repository helpers."""
from __future__ import annotations


class ClientRepository:
    def __init__(self, cursor) -> None:
        self.cursor = cursor

    def list(self, account_id: str, search_query: str | None, limit: int, offset: int) -> list[dict]:
        where = ["account_id = %s"]
        params: list[object] = [account_id]
        if search_query:
            needle = f"%{search_query.lower()}%"
            where.append(
                "(LOWER(first_name) LIKE %s OR LOWER(COALESCE(last_name, '')) LIKE %s OR LOWER(COALESCE(phone, '')) LIKE %s OR LOWER(COALESCE(telegram, '')) LIKE %s)"
            )
            params.extend([needle, needle, needle, needle])
        where_sql = " AND ".join(where)
        self.cursor.execute(
            f"""
            SELECT *
            FROM clients
            WHERE {where_sql}
            ORDER BY created_at DESC
            LIMIT %s OFFSET %s
            """,
            (*params, limit, offset),
        )
        return self.cursor.fetchall()

    def count(self, account_id: str, search_query: str | None) -> int:
        where = ["account_id = %s"]
        params: list[object] = [account_id]
        if search_query:
            needle = f"%{search_query.lower()}%"
            where.append(
                "(LOWER(first_name) LIKE %s OR LOWER(COALESCE(last_name, '')) LIKE %s OR LOWER(COALESCE(phone, '')) LIKE %s OR LOWER(COALESCE(telegram, '')) LIKE %s)"
            )
            params.extend([needle, needle, needle, needle])
        where_sql = " AND ".join(where)
        self.cursor.execute(f"SELECT COUNT(*) AS count FROM clients WHERE {where_sql}", tuple(params))
        return self.cursor.fetchone()["count"]

    def get(self, client_id: str, account_id: str) -> dict | None:
        self.cursor.execute("SELECT * FROM clients WHERE id=%s AND account_id=%s", (client_id, account_id))
        return self.cursor.fetchone()

    def create(self, payload: dict) -> dict:
        self.cursor.execute(
            """
            INSERT INTO clients (id, account_id, first_name, last_name, phone, telegram, created_at, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, NOW(), NOW())
            RETURNING *
            """,
            (
                payload["id"],
                payload["account_id"],
                payload["first_name"],
                payload["last_name"],
                payload["phone"],
                payload["telegram"],
            ),
        )
        return self.cursor.fetchone()

    def update(self, client_id: str, account_id: str, updates: dict) -> dict | None:
        if not updates:
            return self.get(client_id, account_id)
        set_clause = ", ".join([f"{field}=%s" for field in updates] + ["updated_at=NOW()"])
        values = list(updates.values()) + [client_id, account_id]
        self.cursor.execute(
            f"UPDATE clients SET {set_clause} WHERE id=%s AND account_id=%s RETURNING *",
            values,
        )
        return self.cursor.fetchone()

    def delete(self, client_id: str, account_id: str) -> int:
        self.cursor.execute("DELETE FROM clients WHERE id=%s AND account_id=%s", (client_id, account_id))
        return self.cursor.rowcount
