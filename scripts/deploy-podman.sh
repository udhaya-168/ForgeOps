#!/usr/bin/env bash
# Build and verify the local rootless Podman stack.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE_DIR="${ROOT_DIR}/containers"

if [[ -f "${COMPOSE_DIR}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${COMPOSE_DIR}/.env"
  set +a
fi

: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"
: "${FORGEOPS_JWT_SECRET:?FORGEOPS_JWT_SECRET is required}"
: "${FORGEOPS_ADMIN_PASSWORD:?FORGEOPS_ADMIN_PASSWORD is required}"
export POSTGRES_PASSWORD FORGEOPS_JWT_SECRET FORGEOPS_ADMIN_PASSWORD

echo "==> Building images"
cd "${COMPOSE_DIR}"
podman-compose -f compose.yml build

echo "==> Starting stack"
podman-compose -f compose.yml up -d

echo "==> Waiting for stack health"
healthy=false
for _ in $(seq 1 60); do
  if curl -fsS http://127.0.0.1:8080/health >/dev/null 2>&1 \
    && curl -fsS http://127.0.0.1:8080/healthz >/dev/null 2>&1 \
    && curl -fsS http://127.0.0.1:8080/readyz >/dev/null 2>&1; then
    healthy=true
    echo "stack is healthy"
    break
  fi
  sleep 2
done

if [[ "${healthy}" != true ]]; then
  echo "stack did not become healthy" >&2
  podman-compose -f compose.yml ps >&2 || true
  exit 1
fi

echo "==> Smoke tests"
curl -fsS http://127.0.0.1:8080/ | grep -q '<div id="root"></div>'
echo "portal: OK"
curl -fsS http://127.0.0.1:8080/health | python3 -m json.tool
curl -fsS -o /dev/null -w 'task api ready: %{http_code}\n' http://127.0.0.1:8080/ready
curl -fsS -o /dev/null -w 'platform api ready: %{http_code}\n' http://127.0.0.1:8080/readyz
curl -fsS http://127.0.0.1:8080/tasks | python3 -m json.tool

echo "==> Resource usage"
podman stats --no-stream
