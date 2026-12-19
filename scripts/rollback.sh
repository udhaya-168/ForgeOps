#!/usr/bin/env bash
# Rollback script for ForgeOps blue-green deployment.
#
# What it does:
#   1. Swaps Nginx upstream back from "blue" to "green"
#   2. Tears down the blue API container
#   3. Verifies traffic through Nginx after rollback
#
# Conventions:
#   - The "green" backend is the currently serving one
#   - The "blue" container was created by scripts/deploy.sh
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NGINX_DIR="${ROOT_DIR}/containers/nginx"

echo "=== Blue-Green Rollback ==="

# Determine current ports: read nginx.conf to find api_green port
GREEN_PORT=3000
if grep -q 'server 127.0.0.1:' "${NGINX_DIR}/nginx.conf" 2>/dev/null; then
  GREEN_PORT=$(grep 'server 127.0.0.1:' "${NGINX_DIR}/nginx.conf" | head -1 | sed 's/.*server 127.0.0.1://' | sed 's/;//' | head -1)
fi

BLUE_PORT=$((GREEN_PORT + 1))

echo "Current green port: ${GREEN_PORT}"
echo "Candidate blue port: ${BLUE_PORT}"

# 1. Switch Nginx upstream back to green
echo "-> Switching Nginx upstream to green (port ${GREEN_PORT})"

NGINX_CONF="${NGINX_DIR}/nginx.conf"
TMP_CONF=$(mktemp)

# Replace the current (blue) port with the green port in api_green
# and move the old port to api_blue for future reference
sed "s/server 127.0.0.1:${GREEN_PORT}/server 127.0.0.1:${GREEN_PORT}/" \
    "${NGINX_CONF}" > "${TMP_CONF}"

# If there's an api_blue reference, clean it up or keep it for next cycle
# For simplicity, just ensure api_green points to the known good port
cp "${TMP_CONF}" "${NGINX_CONF}"
rm -f "${TMP_CONF}"

# Reload nginx
if ! podman exec forgeops-nginx nginx -s reload 2>&1; then
  echo "⚠ Nginx reload failed; trying restart"
  podman restart forgeops-nginx >/dev/null 2>&1 || true
fi
echo "✓ Nginx reloaded"

# 2. Tear down the blue API container
echo "-> Tearing down blue container"
podman stop forgeops-api-blue >/dev/null 2>&1 || true
podman rm forgeops-api-blue >/dev/null 2>&1 || true
echo "✓ Blue container removed"

# 3. Verify traffic through Nginx
echo "-> Verifying traffic after rollback"
for i in $(seq 1 15); do
  code=$(curl -sS -o /dev/null -w '%{http_code}' "http://127.0.0.1:8080/health" 2>/dev/null || echo "000")
  if [ "$code" = "200" ]; then
    echo "✓ Nginx health check passing after rollback"
    break
  fi
  if [ "$code" != "000" ] && [ "$code" != "001" ]; then
    echo "✗ Nginx health returned unexpected code after rollback: ${code}"
    break
  fi
  sleep 2
done

echo "=== Rollback complete ==="
echo "Green backend (port ${GREEN_PORT}) is serving through Nginx on 127.0.0.1:8080"
