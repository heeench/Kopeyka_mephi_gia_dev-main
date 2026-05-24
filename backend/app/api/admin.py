"""Administrative product control routes."""
from __future__ import annotations

from datetime import UTC, datetime
import json
from uuid import uuid4

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, model_validator

from app.api.deps import api_error, get_auth_payload, get_db
from app.repositories.accounts import AccountRepository
from app.repositories.billing import BillingRepository
from app.services.serializers import serialize_account, serialize_billing_payment, serialize_generation

router = APIRouter(prefix="/admin", tags=["admin"])


def require_admin(payload: dict = Depends(get_auth_payload), db=Depends(get_db)) -> dict:
    account_id = payload["sub"]
    with db.connection() as conn:
        with conn.cursor() as cur:
            account = AccountRepository(cur).get_by_id(account_id)
            if not account or account.get("role") != "admin":
                raise api_error(403, "ADMIN_FORBIDDEN", "Admin role required")
            return account


class AccountUpdateBody(BaseModel):
    role: str | None = Field(default=None, pattern="^(admin|owner)$")
    plan_code: str | None = Field(default=None, min_length=1, max_length=64)
    balance_generations: int | None = Field(default=None, ge=0, le=1_000_000)
    is_active: bool | None = None

    @model_validator(mode="after")
    def require_changes(self):
        if self.role is None and self.plan_code is None and self.balance_generations is None and self.is_active is None:
            raise ValueError("No account fields to update")
        return self


def _iso(value):
    return value.isoformat() if value else None


def _page(limit: int, offset: int) -> dict:
    return {"limit": limit, "offset": offset}


@router.get("/summary")
def admin_summary(_: dict = Depends(require_admin), db=Depends(get_db)):
    with db.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COUNT(*) AS total_accounts,
                    COUNT(*) FILTER (WHERE is_active) AS active_accounts,
                    COUNT(*) FILTER (WHERE NOT is_active) AS blocked_accounts,
                    COALESCE(SUM(balance_generations), 0) AS total_balance
                FROM accounts
                """
            )
            accounts = cur.fetchone()
            cur.execute("SELECT COUNT(*) AS count FROM clients WHERE is_deleted=FALSE")
            clients = cur.fetchone()["count"]
            cur.execute(
                """
                SELECT
                    COUNT(*) AS total_generations,
                    COUNT(*) FILTER (WHERE status='success') AS successful_generations,
                    COUNT(*) FILTER (WHERE status='failed') AS failed_generations,
                    COUNT(*) FILTER (WHERE created_at >= NOW() - INTERVAL '24 hours') AS generations_24h
                FROM generations
                """
            )
            generations = cur.fetchone()
            cur.execute(
                """
                SELECT
                    COUNT(*) AS total_payments,
                    COUNT(*) FILTER (WHERE status='succeeded') AS successful_payments,
                    COALESCE(SUM(amount_rub) FILTER (WHERE status='succeeded'), 0) AS revenue_rub,
                    COALESCE(SUM(generations) FILTER (WHERE status='succeeded'), 0) AS paid_generations
                FROM billing_payments
                """
            )
            payments = cur.fetchone()
    return {"accounts": accounts, "clients": clients, "generations": generations, "payments": payments}


@router.get("/accounts")
def list_accounts(
    _: dict = Depends(require_admin),
    db=Depends(get_db),
    query: str = "",
    status: str = Query("all", pattern="^(all|active|blocked)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    search = f"%{query.strip().lower()}%"
    filters = []
    params: list = []
    if query.strip():
        filters.append(
            "(LOWER(a.email) LIKE %s OR LOWER(a.first_name) LIKE %s OR LOWER(a.last_name) LIKE %s OR LOWER(COALESCE(a.company_name, '')) LIKE %s OR a.phone LIKE %s)"
        )
        params.extend([search, search, search, search, f"%{query.strip()}%"])
    if status == "active":
        filters.append("a.is_active=TRUE")
    elif status == "blocked":
        filters.append("a.is_active=FALSE")
    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    with db.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT COUNT(*) AS count FROM accounts a {where_sql}", tuple(params))
            total = cur.fetchone()["count"]
            cur.execute(
                f"""
                SELECT
                    a.*,
                    COALESCE(client_stats.clients_count, 0) AS clients_count,
                    COALESCE(generation_stats.generations_count, 0) AS generations_count,
                    generation_stats.last_generation_at,
                    COALESCE(payment_stats.revenue_rub, 0) AS revenue_rub
                FROM accounts a
                LEFT JOIN LATERAL (
                    SELECT COUNT(*) AS clients_count
                    FROM clients c
                    WHERE c.account_id=a.id AND c.is_deleted=FALSE
                ) client_stats ON TRUE
                LEFT JOIN LATERAL (
                    SELECT COUNT(*) AS generations_count, MAX(created_at) AS last_generation_at
                    FROM generations g
                    WHERE g.account_id=a.id
                ) generation_stats ON TRUE
                LEFT JOIN LATERAL (
                    SELECT COALESCE(SUM(amount_rub) FILTER (WHERE status='succeeded'), 0) AS revenue_rub
                    FROM billing_payments bp
                    WHERE bp.account_id=a.id
                ) payment_stats ON TRUE
                {where_sql}
                ORDER BY a.created_at DESC
                LIMIT %s OFFSET %s
                """,
                tuple(params + [limit, offset]),
            )
            items = [_serialize_admin_account(row) for row in cur.fetchall()]
    return {"items": items, "total": total, **_page(limit, offset)}


@router.get("/accounts/{account_id}")
def account_detail(account_id: str, _: dict = Depends(require_admin), db=Depends(get_db)):
    with db.connection() as conn:
        with conn.cursor() as cur:
            account = AccountRepository(cur).get_by_id(account_id)
            if not account:
                raise api_error(404, "ACCOUNT_NOT_FOUND", "Account not found")
            cur.execute("SELECT COUNT(*) AS count FROM clients WHERE account_id=%s AND is_deleted=FALSE", (account_id,))
            clients_count = cur.fetchone()["count"]
            cur.execute("SELECT COUNT(*) AS count FROM generations WHERE account_id=%s", (account_id,))
            generations_count = cur.fetchone()["count"]
            cur.execute(
                "SELECT COALESCE(SUM(amount_rub) FILTER (WHERE status='succeeded'), 0) AS revenue_rub FROM billing_payments WHERE account_id=%s",
                (account_id,),
            )
            revenue_rub = cur.fetchone()["revenue_rub"]
            cur.execute(
                """
                SELECT * FROM billing_payments
                WHERE account_id=%s
                ORDER BY created_at DESC
                LIMIT 10
                """,
                (account_id,),
            )
            payments = [serialize_billing_payment(row) for row in cur.fetchall()]
            cur.execute(
                """
                SELECT * FROM generations
                WHERE account_id=%s
                ORDER BY created_at DESC
                LIMIT 10
                """,
                (account_id,),
            )
            generations = [serialize_generation(row) for row in cur.fetchall()]
            cur.execute(
                """
                SELECT id, account_id, type, amount, delta, reason, balance_before, balance_after, meta, created_at
                FROM balance_log
                WHERE account_id=%s
                ORDER BY created_at DESC
                LIMIT 20
                """,
                (account_id,),
            )
            balance_log = [_serialize_balance_log(row) for row in cur.fetchall()]
    return {
        "account": serialize_account(account),
        "stats": {"clients_count": clients_count, "generations_count": generations_count, "revenue_rub": revenue_rub},
        "payments": payments,
        "generations": generations,
        "balance_log": balance_log,
    }


@router.patch("/accounts/{account_id}")
def update_account(account_id: str, body: AccountUpdateBody, admin: dict = Depends(require_admin), db=Depends(get_db)):
    if account_id == admin["id"] and body.is_active is False:
        raise api_error(400, "CANNOT_BLOCK_SELF", "Admin cannot block own account")
    payload = body.model_dump(exclude_none=True)
    with db.connection() as conn:
        with conn.cursor() as cur:
            accounts = AccountRepository(cur)
            before = accounts.get_by_id(account_id)
            if not before:
                raise api_error(404, "ACCOUNT_NOT_FOUND", "Account not found")
            if "plan_code" in payload:
                plan = BillingRepository(cur).get_plan(payload["plan_code"])
                if not plan:
                    raise api_error(422, "PLAN_NOT_FOUND", "Plan not found")
            updated = accounts.update_admin_fields(account_id, payload)
            if "balance_generations" in payload and int(before["balance_generations"]) != int(payload["balance_generations"]):
                BillingRepository(cur).insert_balance_log(
                    {
                        "id": uuid4().hex,
                        "account_id": account_id,
                        "type": "admin_adjustment",
                        "amount": int(payload["balance_generations"]),
                        "balance_before": int(before["balance_generations"]),
                        "balance_after": int(payload["balance_generations"]),
                        "meta": json.dumps({"admin_id": admin["id"]}),
                        "delta": int(payload["balance_generations"]) - int(before["balance_generations"]),
                        "reason": "admin_balance_update",
                        "created_at": datetime.now(UTC),
                    }
                )
    return {"account": serialize_account(updated)}


@router.post("/accounts/{account_id}/block")
def block_account(account_id: str, admin: dict = Depends(require_admin), db=Depends(get_db)):
    if account_id == admin["id"]:
        raise api_error(400, "CANNOT_BLOCK_SELF", "Admin cannot block own account")
    return _set_account_active(account_id, False, db)


@router.post("/accounts/{account_id}/unblock")
def unblock_account(account_id: str, _: dict = Depends(require_admin), db=Depends(get_db)):
    return _set_account_active(account_id, True, db)


@router.get("/payments")
def list_payments(
    _: dict = Depends(require_admin),
    db=Depends(get_db),
    status: str = "",
    account_id: str = "",
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    filters = []
    params = []
    if status:
        filters.append("bp.status=%s")
        params.append(status)
    if account_id:
        filters.append("bp.account_id=%s")
        params.append(account_id)
    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    with db.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT COUNT(*) AS count FROM billing_payments bp {where_sql}", tuple(params))
            total = cur.fetchone()["count"]
            cur.execute(
                f"""
                SELECT bp.*, a.email AS account_email, a.company_name AS account_company
                FROM billing_payments bp
                JOIN accounts a ON a.id=bp.account_id
                {where_sql}
                ORDER BY bp.created_at DESC
                LIMIT %s OFFSET %s
                """,
                tuple(params + [limit, offset]),
            )
            items = [_serialize_admin_payment(row) for row in cur.fetchall()]
    return {"items": items, "total": total, **_page(limit, offset)}


@router.get("/generations")
def list_generations(
    _: dict = Depends(require_admin),
    db=Depends(get_db),
    status: str = "",
    account_id: str = "",
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    filters = []
    params = []
    if status:
        filters.append("g.status=%s")
        params.append(status)
    if account_id:
        filters.append("g.account_id=%s")
        params.append(account_id)
    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    with db.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT COUNT(*) AS count FROM generations g {where_sql}", tuple(params))
            total = cur.fetchone()["count"]
            cur.execute(
                f"""
                SELECT g.*, a.email AS account_email, c.first_name AS client_first_name, c.last_name AS client_last_name
                FROM generations g
                JOIN accounts a ON a.id=g.account_id
                JOIN clients c ON c.id=g.client_id
                {where_sql}
                ORDER BY g.created_at DESC
                LIMIT %s OFFSET %s
                """,
                tuple(params + [limit, offset]),
            )
            items = []
            for row in cur.fetchall():
                item = serialize_generation(row)
                item["account_email"] = row.get("account_email")
                item["client_name"] = f"{row.get('client_first_name') or ''} {row.get('client_last_name') or ''}".strip()
                items.append(item)
    return {"items": items, "total": total, **_page(limit, offset)}


@router.get("/balance-log")
def list_balance_log(
    _: dict = Depends(require_admin),
    db=Depends(get_db),
    account_id: str = "",
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    filters = []
    params = []
    if account_id:
        filters.append("bl.account_id=%s")
        params.append(account_id)
    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    with db.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT COUNT(*) AS count FROM balance_log bl {where_sql}", tuple(params))
            total = cur.fetchone()["count"]
            cur.execute(
                f"""
                SELECT bl.*, a.email AS account_email
                FROM balance_log bl
                JOIN accounts a ON a.id=bl.account_id
                {where_sql}
                ORDER BY bl.created_at DESC
                LIMIT %s OFFSET %s
                """,
                tuple(params + [limit, offset]),
            )
            items = [_serialize_balance_log(row) | {"account_email": row.get("account_email")} for row in cur.fetchall()]
    return {"items": items, "total": total, **_page(limit, offset)}


def _set_account_active(account_id: str, is_active: bool, db) -> dict:
    with db.connection() as conn:
        with conn.cursor() as cur:
            account = AccountRepository(cur).set_active(account_id, is_active)
            if not account:
                raise api_error(404, "ACCOUNT_NOT_FOUND", "Account not found")
            return {"account": serialize_account(account)}


def _serialize_admin_account(row: dict) -> dict:
    item = serialize_account(row)
    item.update(
        {
            "clients_count": int(row.get("clients_count") or 0),
            "generations_count": int(row.get("generations_count") or 0),
            "last_generation_at": _iso(row.get("last_generation_at")),
            "revenue_rub": int(row.get("revenue_rub") or 0),
        }
    )
    return item


def _serialize_admin_payment(row: dict) -> dict:
    item = serialize_billing_payment(row)
    item["account_email"] = row.get("account_email")
    item["account_company"] = row.get("account_company")
    return item


def _serialize_balance_log(row: dict) -> dict:
    return {
        "id": row["id"],
        "account_id": row["account_id"],
        "type": row["type"],
        "amount": row["amount"],
        "delta": row["delta"],
        "reason": row["reason"],
        "balance_before": row.get("balance_before"),
        "balance_after": row.get("balance_after"),
        "meta": row.get("meta") or {},
        "created_at": _iso(row.get("created_at")),
    }
