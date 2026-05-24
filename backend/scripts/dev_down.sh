#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MINIO_PID="$ROOT_DIR/.local/minio.pid"
API_PID="$ROOT_DIR/.local/backend.pid"
WORKER_PID="$ROOT_DIR/.local/worker.pid"

stop_by_pidfile() {
  local name="$1"
  local pid_file="$2"
  if [[ ! -f "$pid_file" ]]; then
    echo "$name: pid file not found ($pid_file)"
    return
  fi

  local pid
  pid="$(cat "$pid_file" 2>/dev/null || true)"
  if [[ -z "$pid" ]]; then
    echo "$name: pid file is empty"
    rm -f "$pid_file"
    return
  fi

  if kill -0 "$pid" >/dev/null 2>&1; then
    echo "Stopping $name (pid $pid) ..."
    kill "$pid" >/dev/null 2>&1 || true
    sleep 1
    if kill -0 "$pid" >/dev/null 2>&1; then
      kill -9 "$pid" >/dev/null 2>&1 || true
    fi
  else
    echo "$name: process $pid is not running"
  fi
  rm -f "$pid_file"
}

stop_by_pidfile "Backend" "$API_PID"
stop_by_pidfile "Worker" "$WORKER_PID"
stop_by_pidfile "MinIO" "$MINIO_PID"

echo "Done."
