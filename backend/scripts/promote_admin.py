#!/usr/bin/env python3
"""Promote an existing account to admin role by email."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.core.config import get_settings
from app.core.database import Database
from app.core.security import create_access_token


def main() -> int:
    parser = argparse.ArgumentParser(description="Promote CarRestyle AI account to admin")
    parser.add_argument("email", help="Account email")
    parser.add_argument("--token", action="store_true", help="Print a fresh admin access token after promotion")
    args = parser.parse_args()

    settings = get_settings()
    db = Database(settings)
    with db.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE accounts
                SET role='admin', updated_at=NOW()
                WHERE LOWER(email)=LOWER(%s)
                RETURNING id, email, role, token_version
                """,
                (args.email,),
            )
            account = cur.fetchone()
            if not account:
                print(f"Account not found: {args.email}", file=sys.stderr)
                return 1
            print(f"Promoted {account['email']} ({account['id']}) to {account['role']}")
            if args.token:
                token = create_access_token(
                    {"sub": account["id"], "email": account["email"], "tv": int(account.get("token_version", 0))},
                    secret=settings.jwt_secret,
                    expires_in_seconds=settings.jwt_expiration_seconds,
                )
                print(f"Access token: {token}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
