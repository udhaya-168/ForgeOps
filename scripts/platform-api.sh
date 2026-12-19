#!/usr/bin/env bash
# Start, stop, inspect or tail the local ForgeOps platform API.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_DIR="$ROOT_DIR/apps/platform-api"
PYTHON="$APP_DIR/.venv/bin/python"
PID_FILE="${FORGEOPS_PLATFORM_API_PID:-/tmp/opencode/forgeops-platform-api.pid}"
LOG_FILE="${FORGEOPS_PLATFORM_API_LOG:-/tmp/opencode/forgeops-platform-api.log}"
HEALTH_URL="${FORGEOPS_PLATFORM_API_HEALTH:-http://127.0.0.1:8090/healthz}"

usage() {
  echo "Usage: $0 {start|stop|restart|status|logs}"
}

is_running() {
  [[ -f "$PID_FILE" ]] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null
}

start() {
  if is_running; then
    echo "Platform API already running (pid $(cat "$PID_FILE"))."
    return 0
  fi
  if [[ ! -x "$PYTHON" ]]; then
    echo "Missing virtualenv at $APP_DIR/.venv. Run: python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt" >&2
    exit 1
  fi

  mkdir -p "$(dirname "$PID_FILE")" "$(dirname "$LOG_FILE")"
  (
    cd "$APP_DIR"
    nohup "$PYTHON" -m app >>"$LOG_FILE" 2>&1 &
    echo $! >"$PID_FILE"
  )

  for _ in $(seq 1 30); do
    if curl -fsS "$HEALTH_URL" >/dev/null 2>&1; then
      echo "Platform API is up: http://127.0.0.1:8090/docs"
      return 0
    fi
    sleep 1
  done

  echo "Platform API did not become healthy. Recent log lines:" >&2
  tail -n 20 "$LOG_FILE" >&2 || true
  exit 1
}

stop() {
  if ! is_running; then
    echo "Platform API is not running."
    rm -f "$PID_FILE"
    return 0
  fi

  local pid
  pid="$(cat "$PID_FILE")"
  kill "$pid"
  for _ in $(seq 1 10); do
    if ! kill -0 "$pid" 2>/dev/null; then
      rm -f "$PID_FILE"
      echo "Platform API stopped."
      return 0
    fi
    sleep 1
  done

  echo "Platform API did not stop after 10s (pid $pid)." >&2
  exit 1
}

status() {
  if is_running; then
    echo "Platform API is running (pid $(cat "$PID_FILE"))."
    curl -fsS "$HEALTH_URL" || true
    echo
  else
    echo "Platform API is stopped."
  fi
}

case "${1:-}" in
  start) start ;;
  stop) stop ;;
  restart) stop; start ;;
  status) status ;;
  logs) tail -n 50 -f "$LOG_FILE" ;;
  *) usage; exit 2 ;;
esac
