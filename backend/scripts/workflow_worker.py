#!/usr/bin/env python3
"""Simple workflow worker for dev/staging integration.

The worker polls generation jobs from PostgreSQL and moves statuses:
pending -> processing -> success

It uses existing internal API endpoint:
PATCH /generations/{id}/status with X-Worker-Token
"""
from __future__ import annotations

from argparse import ArgumentParser
import json
import time
from typing import Any
import urllib.request

import psycopg2
from psycopg2.extras import RealDictCursor

from app.core.config import get_settings
from app.services.generation.image_io import save_result_image
from app.services.generation.providers.base import GenerationExecutionPayload
from app.services.generation.runtime import NoopGenerationExecutionProvider, build_generation_execution_provider


def parse_args():
    parser = ArgumentParser(description="Run workflow status worker.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--poll-interval", type=float, default=2.0)
    parser.add_argument("--processing-seconds", type=int, default=4)
    parser.add_argument("--max-batch", type=int, default=20)
    return parser.parse_args()


def patch_status(base_url: str, worker_token: str, generation_id: str, payload: dict[str, Any]) -> None:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/generations/{generation_id}/status",
        data=body,
        method="PATCH",
        headers={
            "Content-Type": "application/json",
            "X-Worker-Token": worker_token,
        },
    )
    with urllib.request.urlopen(req, timeout=20) as response:
        if response.status != 200:
            raise RuntimeError(f"Unexpected status {response.status} for generation {generation_id}")


def fetch_pending(cur, limit: int):
    cur.execute(
        """
        SELECT id, account_id, prompt, photo_urls, params
        FROM generations
        WHERE status = 'pending'
        ORDER BY created_at ASC
        LIMIT %s
        """,
        (limit,),
    )
    return cur.fetchall()


def fetch_processing_ready(cur, limit: int, processing_seconds: int):
    cur.execute(
        """
        SELECT id, account_id, photo_urls
        FROM generations
        WHERE status = 'processing'
          AND updated_at <= NOW() - (%s || ' seconds')::interval
        ORDER BY updated_at ASC
        LIMIT %s
        """,
        (processing_seconds, limit),
    )
    return cur.fetchall()


def build_noop_failure_payload(account_id: str) -> dict[str, str]:
    return {
        "account_id": account_id,
        "status": "failed",
        "error_code": "GENERATION_PROVIDER_NOT_CONFIGURED",
        "error_message": "No generation execution provider configured",
    }


def main() -> int:
    args = parse_args()
    settings = get_settings()
    provider = build_generation_execution_provider(settings)
    print(
        f"[worker] start base_url={args.base_url} poll={args.poll_interval}s "
        f"processing_seconds={args.processing_seconds}"
    )
    while True:
        try:
            with psycopg2.connect(settings.postgres_dsn) as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(f"SET search_path TO {settings.validated_db_schema}")

                    pending_rows = fetch_pending(cur, args.max_batch)
                    if isinstance(provider, NoopGenerationExecutionProvider):
                        for row in pending_rows:
                            payload = {
                                "account_id": row["account_id"],
                                "status": "processing",
                            }
                            patch_status(args.base_url, settings.worker_token, row["id"], payload)
                            print(f"[worker] {row['id']} -> processing")

                        ready_rows = fetch_processing_ready(cur, args.max_batch, args.processing_seconds)
                        for row in ready_rows:
                            payload = build_noop_failure_payload(row["account_id"])
                            patch_status(args.base_url, settings.worker_token, row["id"], payload)
                            print(f"[worker] {row['id']} -> failed (noop provider)")
                    else:
                        for row in pending_rows:
                            patch_status(
                                args.base_url,
                                settings.worker_token,
                                row["id"],
                                {"account_id": row["account_id"], "status": "processing"},
                            )
                            print(f"[worker] {row['id']} -> processing")
                            try:
                                params = row.get("params") or {}
                                if isinstance(params, str):
                                    params = json.loads(params)
                                options = params.get("options", {}) if isinstance(params, dict) else {}
                                result = provider.execute(
                                    GenerationExecutionPayload(
                                        generation_id=row["id"],
                                        account_id=row["account_id"],
                                        prompt=row.get("prompt") or "",
                                        photo_urls=list(row.get("photo_urls") or []),
                                        options=options if isinstance(options, dict) else {},
                                    )
                                )
                                result_url, thumbnail_url = save_result_image(
                                    result.image_bgr,
                                    settings,
                                    generation_id=row["id"],
                                )
                                patch_status(
                                    args.base_url,
                                    settings.worker_token,
                                    row["id"],
                                    {
                                        "account_id": row["account_id"],
                                        "status": "success",
                                        "result_url": result_url,
                                        "thumbnail_url": thumbnail_url,
                                    },
                                )
                                print(f"[worker] {row['id']} -> success (provider)")
                            except Exception as exc:
                                patch_status(
                                    args.base_url,
                                    settings.worker_token,
                                    row["id"],
                                    {
                                        "account_id": row["account_id"],
                                        "status": "failed",
                                        "error_code": "GENERATION_PROVIDER_ERROR",
                                        "error_message": str(exc),
                                    },
                                )
                                print(f"[worker] {row['id']} -> failed ({exc})")

            time.sleep(args.poll_interval)
        except KeyboardInterrupt:
            print("[worker] stopped by user")
            return 0
        except Exception as exc:
            print(f"[worker] error: {exc}")
            time.sleep(max(1.0, args.poll_interval))

if __name__ == "__main__":
    raise SystemExit(main())
