#!/usr/bin/env bash
# Create a local admin, token, and ForgeOps repository in Gitea.
# The token is kept in a shell variable and never written to the repository.
set -euo pipefail

: "${GITEA_ADMIN_PASSWORD:?GITEA_ADMIN_PASSWORD is required}"

BASE_URL="${GITEA_URL:-http://127.0.0.1:3001}"
ADMIN_USER="${GITEA_ADMIN_USER:-forgeopsadmin}"
ADMIN_PASS="$GITEA_ADMIN_PASSWORD"
ADMIN_EMAIL="${GITEA_ADMIN_EMAIL:-admin@forgeops.local}"

echo "==> Waiting for Gitea"
for _ in $(seq 1 30); do
  if curl -fsS "${BASE_URL}/api/healthz" >/dev/null 2>&1; then break; fi
  sleep 1
done

echo "==> Ensuring admin user exists"
if ! curl -fsS "${BASE_URL}/api/v1/users/${ADMIN_USER}" >/dev/null 2>&1; then
  podman exec -u 1000 forgeops-gitea gitea admin user create \
    --username "${ADMIN_USER}" \
    --password "${ADMIN_PASS}" \
    --email "${ADMIN_EMAIL}" \
    --admin --must-change-password=false
fi

echo "==> Creating API token"
TOKEN=$(curl -fsS -u "${ADMIN_USER}:${ADMIN_PASS}" \
  -X POST "${BASE_URL}/api/v1/users/${ADMIN_USER}/tokens" \
  -H 'Content-Type: application/json' \
  -d '{"name":"cli","scopes":["all"]}' | python3 -c 'import sys,json; print(json.load(sys.stdin)["sha1"])')

echo "==> Ensuring ForgeOps repository exists"
if ! curl -fsS "${BASE_URL}/api/v1/repos/${ADMIN_USER}/ForgeOps" >/dev/null 2>&1; then
  curl -fsS -X POST "${BASE_URL}/api/v1/user/repos" \
    -H "Authorization: token ${TOKEN}" \
    -H 'Content-Type: application/json' \
    -d '{"name":"ForgeOps","description":"Self-Hosted Enterprise DevOps Automation Platform","private":false}' >/dev/null
fi

echo "==> Adding Gitea remote"
if ! git remote get-url gitea >/dev/null 2>&1; then
  git remote add gitea "${BASE_URL}/${ADMIN_USER}/ForgeOps.git"
fi

echo "==> Pushing main"
GIT_TERMINAL_PROMPT=0 git -c "http.extraHeader=Authorization: token ${TOKEN}" push gitea main

echo "Done. Gitea remote: ${BASE_URL}/${ADMIN_USER}/ForgeOps.git"
