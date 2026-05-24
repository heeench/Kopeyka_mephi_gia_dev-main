"""Create a demo account for manual API testing."""
from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
import json
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.config import get_settings
from app.core.database import Database
from app.core.security import hash_password
from app.repositories.billing import BillingRepository


def main() -> None:
    settings = get_settings()
    db = Database(settings)
    db.initialize()

    email = "demo@carrestyle.ai"
    password = "demo12345"
    now = datetime.now(UTC)

    with db.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM accounts WHERE LOWER(email)=LOWER(%s)", (email,))
            existing = cur.fetchone()
            if existing:
                print(f"Demo account already exists: {email}")
                print(f"Password: {password}")
                return

            account_id = uuid4().hex
            cur.execute(
                """
                INSERT INTO accounts (
                    id, first_name, last_name, email, phone, password_hash, role,
                    company_name, plan_code, balance_generations, is_active, created_at, updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, 'owner', %s, %s, %s, TRUE, %s, %s)
                """,
                (
                    account_id,
                    "Demo",
                    "Owner",
                    email,
                    "+70000000000",
                    hash_password(password),
                    "Demo Owner",
                    "trial",
                    settings.free_generations_on_signup,
                    now,
                    now,
                ),
            )
            BillingRepository(cur).insert_balance_log(
                {
                    "id": uuid4().hex,
                    "account_id": account_id,
                    "type": "trial_credit",
                    "amount": settings.free_generations_on_signup,
                    "balance_before": 0,
                    "balance_after": settings.free_generations_on_signup,
                    "meta": json.dumps({}),
                    "delta": settings.free_generations_on_signup,
                    "reason": "signup_bonus",
                    "created_at": now,
                }
            )

    print(f"Created demo account: {email}")
    print(f"Password: {password}")


if __name__ == "__main__":
    main()
