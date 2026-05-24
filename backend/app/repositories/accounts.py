"""Account and auth repository helpers."""
from __future__ import annotations


class AccountRepository:
    def __init__(self, cursor) -> None:
        self.cursor = cursor

    def get_by_email(self, email: str) -> dict | None:
        self.cursor.execute("SELECT * FROM accounts WHERE LOWER(email)=LOWER(%s)", (email,))
        return self.cursor.fetchone()

    def get_by_id(self, account_id: str) -> dict | None:
        self.cursor.execute("SELECT * FROM accounts WHERE id=%s", (account_id,))
        return self.cursor.fetchone()

    def get_by_phone(self, phone: str) -> dict | None:
        self.cursor.execute("SELECT * FROM accounts WHERE phone=%s", (phone,))
        return self.cursor.fetchone()

    def create(self, payload: dict) -> None:
        self.cursor.execute(
            """
            INSERT INTO accounts (
                id, first_name, last_name, email, phone, password_hash, role,
                company_name, plan_code, email_verified_at, balance_generations, is_active, created_at, updated_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                payload["id"],
                payload["first_name"],
                payload["last_name"],
                payload["email"],
                payload["phone"],
                payload["password_hash"],
                payload["role"],
                payload["company_name"],
                payload["plan_code"],
                payload["email_verified_at"],
                payload["balance_generations"],
                payload["is_active"],
                payload["created_at"],
                payload["updated_at"],
            ),
        )

    def update_password(self, account_id: str, password_hash: str) -> None:
        self.cursor.execute(
            "UPDATE accounts SET password_hash=%s, updated_at=NOW() WHERE id=%s",
            (password_hash, account_id),
        )

    def bump_token_version(self, account_id: str) -> int:
        self.cursor.execute(
            """
            UPDATE accounts
            SET token_version = token_version + 1, updated_at = NOW()
            WHERE id=%s
            RETURNING token_version
            """,
            (account_id,),
        )
        row = self.cursor.fetchone()
        return row["token_version"]

    def verify_email(self, account_id: str) -> None:
        self.cursor.execute(
            "UPDATE accounts SET email_verified_at=NOW(), updated_at=NOW() WHERE id=%s",
            (account_id,),
        )

    def set_plan_code(self, account_id: str, plan_code: str) -> None:
        self.cursor.execute(
            "UPDATE accounts SET plan_code=%s, updated_at=NOW() WHERE id=%s",
            (plan_code, account_id),
        )

    def debit_generations(self, account_id: str, amount: int) -> int:
        self.cursor.execute(
            """
            UPDATE accounts
            SET balance_generations = balance_generations - %s, updated_at = NOW()
            WHERE id=%s AND balance_generations >= %s
            RETURNING balance_generations
            """,
            (amount, account_id, amount),
        )
        row = self.cursor.fetchone()
        if not row:
            raise ValueError(("BALANCE_EMPTY", "Insufficient generations balance", 402))
        return row["balance_generations"]

    def credit_generations(self, account_id: str, amount: int) -> int:
        self.cursor.execute(
            """
            UPDATE accounts
            SET balance_generations = balance_generations + %s, updated_at = NOW()
            WHERE id=%s
            RETURNING balance_generations
            """,
            (amount, account_id),
        )
        row = self.cursor.fetchone()
        return row["balance_generations"]

    def set_active(self, account_id: str, is_active: bool) -> dict | None:
        self.cursor.execute(
            """
            UPDATE accounts
            SET is_active=%s, token_version = token_version + 1, updated_at=NOW()
            WHERE id=%s
            RETURNING *
            """,
            (is_active, account_id),
        )
        return self.cursor.fetchone()

    def update_admin_fields(self, account_id: str, payload: dict) -> dict | None:
        fields = []
        values = []
        for column in ("role", "plan_code", "balance_generations", "is_active"):
            if column in payload:
                fields.append(f"{column}=%s")
                values.append(payload[column])
        if not fields:
            return self.get_by_id(account_id)
        values.append(account_id)
        self.cursor.execute(
            f"""
            UPDATE accounts
            SET {", ".join(fields)}, token_version = token_version + 1, updated_at=NOW()
            WHERE id=%s
            RETURNING *
            """,
            tuple(values),
        )
        return self.cursor.fetchone()
