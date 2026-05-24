#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_PYTHON="${VENV_PYTHON:-$ROOT_DIR/.venv/bin/python}"

if [[ ! -x "$VENV_PYTHON" ]]; then
  echo "Python executable not found: $VENV_PYTHON"
  exit 1
fi

export PYTHONPATH="$ROOT_DIR${PYTHONPATH:+:$PYTHONPATH}"

cd "$ROOT_DIR"

exec "$VENV_PYTHON" -u "$ROOT_DIR/scripts/workflow_worker.py" \
  --base-url "${WORKER_API_BASE_URL:-http://127.0.0.1:8000}" \
  --poll-interval "${WORKER_POLL_INTERVAL:-2.0}" \
  --processing-seconds "${WORKER_PROCESSING_SECONDS:-4}" \
  --max-batch "${WORKER_MAX_BATCH:-20}"
