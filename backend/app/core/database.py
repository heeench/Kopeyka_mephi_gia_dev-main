"""PostgreSQL connection and migration helpers."""
from __future__ import annotations

from contextlib import contextmanager

from app.core.config import AppSettings

try:
    import psycopg2
    from psycopg2 import sql
    from psycopg2.extras import RealDictCursor
except ImportError:  # pragma: no cover
    psycopg2 = None
    sql = None
    RealDictCursor = None


class Database:
    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        if psycopg2 is None:
            raise RuntimeError("psycopg2 is not installed. Run: pip install -r requirements.txt")

    @contextmanager
    def connection(self):
        conn = psycopg2.connect(self.settings.postgres_dsn, cursor_factory=RealDictCursor)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    sql.SQL("SET search_path TO {}").format(
                        sql.Identifier(self.settings.validated_db_schema)
                    )
                )
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        self._ensure_schema()
        self._ensure_migrations_table()
        self._apply_migrations()

    def _ensure_schema(self) -> None:
        with psycopg2.connect(self.settings.postgres_dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(
                        sql.Identifier(self.settings.validated_db_schema)
                    )
                )

    def _ensure_migrations_table(self) -> None:
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS schema_migrations (
                        version TEXT PRIMARY KEY,
                        applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )

    def _applied_versions(self) -> set[str]:
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT version FROM schema_migrations")
                return {row["version"] for row in cur.fetchall()}

    def _apply_migrations(self) -> None:
        applied = self._applied_versions()
        for migration_path in sorted(self.settings.migrations_dir.glob("*.sql")):
            version = migration_path.name
            if version in applied:
                continue
            with self.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(migration_path.read_text(encoding="utf-8"))
                    cur.execute(
                        "INSERT INTO schema_migrations (version) VALUES (%s)",
                        (version,),
                    )
