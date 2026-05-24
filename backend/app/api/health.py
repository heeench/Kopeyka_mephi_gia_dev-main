"""Health check routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def healthcheck(db=Depends(get_db)):
    with db.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 AS ok")
            row = cur.fetchone()
    return {
        "status": "ok",
        "database": "ok" if row and row.get("ok") == 1 else "unknown",
    }
