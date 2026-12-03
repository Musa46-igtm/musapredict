#!/usr/bin/env bash
set -Eeuo pipefail

export PORT="${PORT:-3000}"
export PYTHON_PORT="${PYTHON_PORT:-8001}"
export PYTHON_URL="${PYTHON_URL:-http://127.0.0.1:${PYTHON_PORT}}"

# The predictor falls back to PORT before PYTHON_PORT, while Node owns the
# published PORT. Clear PORT for this child so the two services stay separate.
(unset PORT; python3 artifacts/python-predictor/app.py) &
PYTHON_PID=$!

node --enable-source-maps artifacts/api-server/dist/index.mjs &
NODE_PID=$!

cleanup() {
  kill "${NODE_PID}" "${PYTHON_PID}" 2>/dev/null || true
  wait "${NODE_PID}" "${PYTHON_PID}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

wait -n "${NODE_PID}" "${PYTHON_PID}"
status=$?
exit "${status}"
