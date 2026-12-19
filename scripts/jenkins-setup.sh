#!/usr/bin/env bash
# Configure the Gitea webhook that triggers the Jenkins pipeline.
# Credentials stay in shell variables; nothing is written to the repository.
set -euo pipefail

GITEA_URL="${GITEA_URL:-http://127.0.0.1:3001}"
JENKINS_URL="${JENKINS_URL:-http://127.0.0.1:8082}"
ADMIN_USER="${GITEA_ADMIN_USER:-forgeopsadmin}"
ADMIN_PASS="${GITEA_ADMIN_PASSWORD:-local-dev-password}"

echo "==> Waiting for Jenkins"
for _ in $(seq 1 60); do
  if curl -fsS "${JENKINS_URL}/login" >/dev/null 2>&1; then break; fi
  sleep 2
done

echo "==> Getting Gitea API token"
TOKEN=$(curl -fsS -u "${ADMIN_USER}:${ADMIN_PASS}" \
  -X POST "${GITEA_URL}/api/v1/users/${ADMIN_USER}/tokens" \
  -H 'Content-Type: application/json' \
  -d '{"name":"jenkins-webhook-setup","scopes":["all"]}' \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["sha1"])')

WEBHOOK_URL="${JENKINS_URL}/generic-webhook-trigger/invoke?token=forgeops"

echo "==> Ensuring webhook exists"
if ! curl -fsS -H "Authorization: token ${TOKEN}" \
    "${GITEA_URL}/api/v1/repos/${ADMIN_USER}/ForgeOps/hooks" \
    | python3 -c 'import sys,json; raise SystemExit(0 if any(h.get("config",{}).get("url")=="'"${WEBHOOK_URL}"'" for h in json.load(sys.stdin)) else 1)'; then
  curl -fsS -H "Authorization: token ${TOKEN}" \
    -X POST "${GITEA_URL}/api/v1/repos/${ADMIN_USER}/ForgeOps/hooks" \
    -H 'Content-Type: application/json' \
    -d '{"type":"gogs","active":true,"events":["push"],"config":{"url":"'"${WEBHOOK_URL}"'","content_type":"json"}}' >/dev/null
fi

echo "Webhook configured: ${WEBHOOK_URL}"
echo "Jenkins job: ${JENKINS_URL}/job/forgeops-pipeline/"
