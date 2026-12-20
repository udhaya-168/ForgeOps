#!/usr/bin/env bash
# Build and verify the local rootless Podman stack.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE_DIR="${ROOT_DIR}/containers"

: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"
export POSTGRES_PASSWORD

echo "==> Building images"
cd "${COMPOSE_DIR}"
podman-compose build

echo "==> Starting stack"
podman-compose up -d

echo "==> Waiting for Nginx health"
for _ in $(seq 1 60); do
  if curl -fsS http://127.0.0.1:8080/health >/dev/null 2>&1; then
    echo "stack is healthy"
    break
  fi
  sleep 2
done

echo "==> Smoke tests"
curl -fsS http://127.0.0.1:8080/health | python3 -m json.tool
curl -fsS -o /dev/null -w 'ready: %{http_code}\n' http://127.0.0.1:8080/ready
curl -fsS http://127.0.0.1:8080/tasks | python3 -m json.tool

echo "==> Resource usage"
podman stats --no-stream
