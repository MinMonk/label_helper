#!/usr/bin/env bash
set -euo pipefail

PORT="${PORT:-8000}"

find_tunnel_pids() {
  ps -axo pid=,command= 2>/dev/null \
    | awk -v port="${PORT}" '
      /cloudflared/ && /tunnel/ && /--url/ &&
      ($0 ~ ("127\\.0\\.0\\.1:" port) || $0 ~ ("localhost:" port)) {
        print $1
      }
    ' || true
}

find_app_pids() {
  if ! command -v lsof >/dev/null 2>&1; then
    return 0
  fi

  for pid in $(lsof -tiTCP:"${PORT}" -sTCP:LISTEN 2>/dev/null || true); do
    command="$(ps -p "${pid}" -o command= 2>/dev/null || true)"
    if [[ "${command}" == *"main.py"* ]]; then
      echo "${pid}"
    fi
  done
}

stop_pid_list() {
  local name="$1"
  local pid_list="$2"
  local found=0

  while IFS= read -r pid; do
    [[ -n "${pid}" ]] || continue
    found=1
    if kill -0 "${pid}" >/dev/null 2>&1; then
      echo "Stopping ${name} PID ${pid}..."
      kill "${pid}" >/dev/null 2>&1 || true
    fi
  done <<< "${pid_list}"

  if [[ "${found}" -eq 0 ]]; then
    echo "No ${name} process found."
    return 0
  fi

  sleep 1

  while IFS= read -r pid; do
    [[ -n "${pid}" ]] || continue
    if kill -0 "${pid}" >/dev/null 2>&1; then
      echo "Force stopping ${name} PID ${pid}..."
      kill -9 "${pid}" >/dev/null 2>&1 || true
    fi
  done <<< "${pid_list}"
}

TUNNEL_PIDS="$(find_tunnel_pids || true)"
APP_PIDS="$(find_app_pids || true)"

stop_pid_list "Cloudflare Tunnel" "${TUNNEL_PIDS}"
stop_pid_list "label helper" "${APP_PIDS}"

echo "Shutdown finished for port ${PORT}."
