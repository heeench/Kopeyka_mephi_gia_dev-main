#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MINIO_BIN="$ROOT_DIR/.local/bin/minio"
MC_BIN="$ROOT_DIR/.local/bin/mc"
MINIO_DATA_DIR="${MINIO_DATA_DIR:-$ROOT_DIR/.local/minio-data-v2}"
MINIO_CONFIG_DIR="${MINIO_CONFIG_DIR:-$ROOT_DIR/.local/minio-config-v2}"
MC_CONFIG_DIR="${MC_CONFIG_DIR:-$ROOT_DIR/.local/mc-v2}"
MINIO_LOG="$ROOT_DIR/.local/minio.log"
MINIO_PID="$ROOT_DIR/.local/minio.pid"
API_LOG="$ROOT_DIR/.local/backend.log"
API_PID="$ROOT_DIR/.local/backend.pid"
WORKER_LOG="$ROOT_DIR/.local/worker.log"
WORKER_PID="$ROOT_DIR/.local/worker.pid"

MINIO_HOST="${MINIO_HOST:-127.0.0.1}"
MINIO_PORT="${MINIO_PORT:-9000}"
MINIO_CONSOLE_PORT="${MINIO_CONSOLE_PORT:-9001}"
MINIO_ROOT_USER="${MINIO_ROOT_USER:-minioadmin}"
MINIO_ROOT_PASSWORD="${MINIO_ROOT_PASSWORD:-minioadmin}"
MINIO_CORS_ORIGIN="${MINIO_CORS_ORIGIN:-http://localhost:5173}"

API_HOST="${API_HOST:-127.0.0.1}"
API_PORT="${API_PORT:-8000}"
WORKER_ENABLED="${WORKER_ENABLED:-true}"
WORKER_POLL_INTERVAL="${WORKER_POLL_INTERVAL:-2.0}"
WORKER_PROCESSING_SECONDS="${WORKER_PROCESSING_SECONDS:-4}"
WORKER_ENABLED_NORMALIZED="$(printf '%s' "$WORKER_ENABLED" | tr '[:upper:]' '[:lower:]')"

MINIO_ALIAS="${MINIO_ALIAS:-local}"
SOURCE_BUCKET="${SOURCE_BUCKET:-carrestyle-source}"
RESULTS_BUCKET="${RESULTS_BUCKET:-carrestyle-results}"

mkdir -p "$ROOT_DIR/.local" "$MINIO_DATA_DIR" "$MINIO_CONFIG_DIR" "$MC_CONFIG_DIR"

LEGACY_MINIO_DATA_DIR="$ROOT_DIR/.local/minio-data"
if [[ "$MINIO_DATA_DIR" != "$LEGACY_MINIO_DATA_DIR" && -d "$LEGACY_MINIO_DATA_DIR" ]]; then
  echo "Using MinIO data dir: $MINIO_DATA_DIR"
  echo "Legacy MinIO data dir detected at $LEGACY_MINIO_DATA_DIR and will be ignored."
  echo "Set MINIO_DATA_DIR explicitly if you need to reuse a custom location."
fi

if [[ ! -x "$MINIO_BIN" ]]; then
  echo "MinIO binary not found at $MINIO_BIN"
  echo "Download it first or place minio binary there."
  exit 1
fi

if [[ ! -x "$MC_BIN" ]]; then
  echo "mc binary not found at $MC_BIN"
  echo "Download it first or place mc binary there."
  exit 1
fi

if [[ ! -x "$ROOT_DIR/.venv/bin/python" ]]; then
  echo "Python venv is missing. Create .venv and install requirements first."
  exit 1
fi

is_running() {
  local pid_file="$1"
  if [[ -f "$pid_file" ]]; then
    local pid
    pid="$(cat "$pid_file" 2>/dev/null || true)"
    if [[ -n "$pid" ]] && kill -0 "$pid" >/dev/null 2>&1; then
      return 0
    fi
  fi
  return 1
}

wait_for_minio() {
  local attempts=20
  local sleep_seconds=1
  local i

  for ((i=1; i<=attempts; i++)); do
    if env MC_CONFIG_DIR="$MC_CONFIG_DIR" \
      "$MC_BIN" alias set "$MINIO_ALIAS" "http://$MINIO_HOST:$MINIO_PORT" "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" \
      >/dev/null 2>&1; then
      return 0
    fi
    sleep "$sleep_seconds"
  done

  echo "MinIO did not become ready in time."
  return 1
}

if is_running "$MINIO_PID"; then
  echo "MinIO already running (pid $(cat "$MINIO_PID"))"
else
  echo "Starting MinIO on $MINIO_HOST:$MINIO_PORT ..."
  nohup env \
    MINIO_ROOT_USER="$MINIO_ROOT_USER" \
    MINIO_ROOT_PASSWORD="$MINIO_ROOT_PASSWORD" \
    MINIO_API_CORS_ALLOW_ORIGIN="$MINIO_CORS_ORIGIN" \
    "$MINIO_BIN" server "$MINIO_DATA_DIR" \
    --config-dir "$MINIO_CONFIG_DIR" \
    --address ":$MINIO_PORT" \
    --console-address ":$MINIO_CONSOLE_PORT" \
    > "$MINIO_LOG" 2>&1 &
  echo $! > "$MINIO_PID"
  sleep 1
fi

echo "Configuring MinIO buckets ..."
wait_for_minio
env MC_CONFIG_DIR="$MC_CONFIG_DIR" "$MC_BIN" mb --ignore-existing "$MINIO_ALIAS/$SOURCE_BUCKET" >/dev/null
env MC_CONFIG_DIR="$MC_CONFIG_DIR" "$MC_BIN" mb --ignore-existing "$MINIO_ALIAS/$RESULTS_BUCKET" >/dev/null
env MC_CONFIG_DIR="$MC_CONFIG_DIR" "$MC_BIN" anonymous set download "$MINIO_ALIAS/$SOURCE_BUCKET" >/dev/null
env MC_CONFIG_DIR="$MC_CONFIG_DIR" "$MC_BIN" anonymous set download "$MINIO_ALIAS/$RESULTS_BUCKET" >/dev/null

if is_running "$API_PID"; then
  echo "Backend already running (pid $(cat "$API_PID"))"
else
  echo "Starting backend on $API_HOST:$API_PORT ..."
  (
    cd "$ROOT_DIR"
    nohup env API_HOST="$API_HOST" API_PORT="$API_PORT" "$ROOT_DIR/scripts/run_api.sh" > "$API_LOG" 2>&1 &
    echo $! > "$API_PID"
  )
  sleep 1
fi

if [[ "$WORKER_ENABLED_NORMALIZED" == "true" ]]; then
  if is_running "$WORKER_PID"; then
    echo "Worker already running (pid $(cat "$WORKER_PID"))"
  else
    echo "Starting workflow worker ..."
    (
      cd "$ROOT_DIR"
      nohup env \
        WORKER_API_BASE_URL="http://$API_HOST:$API_PORT" \
        WORKER_POLL_INTERVAL="$WORKER_POLL_INTERVAL" \
        WORKER_PROCESSING_SECONDS="$WORKER_PROCESSING_SECONDS" \
        "$ROOT_DIR/scripts/run_worker.sh" \
        > "$WORKER_LOG" 2>&1 &
      echo $! > "$WORKER_PID"
    )
    sleep 1
  fi
else
  echo "Worker disabled (WORKER_ENABLED=false)"
fi

echo "Done."
echo "MinIO API:      http://$MINIO_HOST:$MINIO_PORT"
echo "MinIO Console:  http://$MINIO_HOST:$MINIO_CONSOLE_PORT"
echo "Backend API:    http://$API_HOST:$API_PORT"
if [[ "$WORKER_ENABLED_NORMALIZED" == "true" ]]; then
  echo "Worker:         enabled"
else
  echo "Worker:         disabled"
fi
echo "Logs:"
echo "  $MINIO_LOG"
echo "  $API_LOG"
if [[ "$WORKER_ENABLED_NORMALIZED" == "true" ]]; then
  echo "  $WORKER_LOG"
fi
