#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${PORT:-8000}"
HOST="${HOST:-127.0.0.1}"
LOCAL_URL="http://${HOST}:${PORT}"
PYTHON_BIN="${PYTHON_BIN:-python3}"
APP_PID=""

cleanup() {
  if [[ -n "${APP_PID}" ]] && kill -0 "${APP_PID}" >/dev/null 2>&1; then
    echo "Stopping label helper..."
    kill "${APP_PID}" >/dev/null 2>&1 || true
    wait "${APP_PID}" 2>/dev/null || true
  fi
}

trap cleanup EXIT INT TERM

cd "${APP_DIR}"

if ! command -v cloudflared >/dev/null 2>&1; then
  echo "cloudflared is not installed." >&2
  echo "Install it with: HOMEBREW_NO_AUTO_UPDATE=1 brew install cloudflared" >&2
  exit 1
fi

if lsof -nP -iTCP:"${PORT}" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Port ${PORT} is already in use; reusing the existing local service."
else
  echo "Starting label helper on ${LOCAL_URL}..."
  "${PYTHON_BIN}" main.py --host 0.0.0.0 --port "${PORT}" &
  APP_PID="$!"
fi

echo "Waiting for ${LOCAL_URL}/api/health..."
for _ in {1..20}; do
  if curl --noproxy '*' -fsS "${LOCAL_URL}/api/health" >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done

if ! curl --noproxy '*' -fsS "${LOCAL_URL}/api/health" >/dev/null 2>&1; then
  echo "Local service did not become ready: ${LOCAL_URL}" >&2
  exit 1
fi

echo "Starting Cloudflare Tunnel..."
echo "Share the https://*.trycloudflare.com URL printed below."
cloudflared tunnel --url "${LOCAL_URL}"
