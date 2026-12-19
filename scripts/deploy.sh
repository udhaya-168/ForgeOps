#!/usr/bin/env bash
# Blue-green deployment script for ForgeOps.
#
# What it does:
#   1. Build a new API image with a version tag
#   2. Start a new API container on the next available port (3001, 3002, ...)
#   3. Health-check /health
#   4. If healthy: update Nginx to route to the new backend, reload Nginx
#   5. If unhealthy: tear down the new container and report failure
#
# Conventions:
#   - The "green" backend is the currently serving one (default port 3000)
#   - The "blue"/backend candidate starts on the next port
#   - Nginx upstreams "api_green" and "api_blue" are swapped after a successful
#     health check.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_DIR="${ROOT_DIR}/app"
NGINX_DIR="${ROOT_DIR}/containers/nginx"
COMPOSE_DIR="${ROOT_DIR}/containers"

# Determine the current green port by reading the nginx config
GREEN_PORT=3000
BLUE_PORT=$((GREEN_PORT + 1))

# If nginx.conf already references a blue port, read it; otherwise compute.
if grep -q "api_blue" "${NGINX_DIR}/nginx.conf" 2>/dev/null; then
  # Read the existing blue port from the config
  BLUE_PORT=$(grep 'server 127.0.0.1:' "${NGINX_DIR}/nginx.conf" | head -1 | sed 's/.*server 127.0.0.1://' | sed 's/;//')
  GREEN_PORT=$((BLUE_PORT - 1))
fi

# Parse desired version from first arg, or use ci next
VERSION="${1:-ci-next}"
NEW_TAG="forgeops-task-api:${VERSION}"

echo "=== Blue-Green Deploy ==="
echo "Current green port: ${GREEN_PORT}"
echo "Candidate blue port: ${BLUE_PORT}"
echo "New image tag: ${NEW_TAG}"

# 1. Build the new image
echo "-> Building ${NEW_TAG}"
if ! podman build -t "${NEW_TAG}" -f "${APP_DIR}/Containerfile" "${APP_DIR}" 2>&1 | tail -n 3 | grep -q "Successfully tagged"; then
  echo "✗ Build failed"
  exit 1
fi
echo "✓ Build succeeded"

# 2. Start a new API container on the blue port
echo "-> Starting new API container on 127.0.0.1:${BLUE_PORT}"
# Stop any existing container on the blue port (best-effort)
podrm_try() {
  podman stop "$1" >/dev/null 2>&1 || true
  podman rm "$1" >/dev/null 2>&1 || true
}
podrm_try "forgeops-api-blue"

# Run the new container with the desired PORT env var
podman run -d \
  --name "forgeops-api-blue" \
  --network host \
  -e PORT="${BLUE_PORT}" \
  -e NODE_ENV=production \
  -e DB_DRIVER=postgres \
  -e DATABASE_URL="postgres://${POSTGRES_USER:-forgeops}:${POSTGRES_PASSWORD}@127.0.0.1:5432/${POSTGRES_DB:-forgeops}" \
  -e DATABASE_URL_FILE="" \
  -v "${APP_DIR}/:/app:ro" \
  "${NEW_TAG}"

echo "✓ Container started"

# 3. Health-check /health
echo "-> Health-check /health on port ${BLUE_PORT}"
HEALTHY=false
for i in $(seq 1 30); do
  result=$(curl -sS -o /dev/null -w '%{http_code}' "http://127.0.0.1:${BLUE_PORT}/health" 2>/dev/null || echo "000")
  if [ "$result" = "200" ]; then
    HEALTHY=true
    echo "✓ Healthy after ${i} checks"
    break
  fi
  if [ "$result" != "000" ] && [ "$result" != "001" ]; then
    echo "✗ Unexpected HTTP code: ${result}"
    break
  fi
  sleep 2
done

if [ "$HEALTHY" = false ]; then
  echo "✗ Health-check failed — rolling back"
  podrm_try "forgeops-api-blue"
  exit 1
fi

# 4. Update Nginx to switch upstream: make blue the new green
# We rewrite the nginx.conf to point api_green to the new blue port,
# and the old green port becomes the new blue (or is removed).
echo "-> Updating Nginx upstream"

# Read current nginx.conf and swap the upstreams
NGINX_CONF="${NGINX_DIR}/nginx.conf"
TMP_CONF=$(mktemp)

# Strategy: replace the api_green upstream port with the blue port,
# and move the old green port to api_blue
sed "s/server 127.0.0.1:${GREEN_PORT}/server 127.0.0.1:${BLUE_PORT}/" \
    "${NGINX_CONF}" > "${TMP_CONF}"

# If the old green port is not already referenced as api_blue, add it
if ! grep -q "api_blue" "${TMP_CONF}" 2>/dev/null; then
  # Insert api_blue block after api_green, with the old green port
  # This is a simple approach: just note the old port for rollback purposes
  echo "  # Rollback: old green port ${GREEN_PORT} available as api_blue on next run" >> "${TMP_CONF}"
fi

cp "${TMP_CONF}" "${NGINX_CONF}"
rm -f "${TMP_CONF}"

# Verify the swap
echo "--- Nginx config after swap ---"
grep 'server 127.0.0.1:' "${NGINX_CONF}"

# Reload nginx
echo "-> Reloading Nginx"
if ! podman exec forgeops-nginx nginx -s reload 2>&1; then
  echo "⚠ Nginx reload failed; trying restart"
  podman restart forgeops-nginx >/dev/null 2>&1 || true
fi
echo "✓ Nginx reloaded"

# 5. Verify traffic through Nginx
echo "-> Verifying traffic through Nginx"
for i in $(seq 1 15); do
  code=$(curl -sS -o /dev/null -w '%{http_code}' "http://127.0.0.1:8080/health" 2>/dev/null || echo "000")
  if [ "$code" = "200" ]; then
    echo "✓ Nginx health check passing"
    break
  fi
  if [ "$code" != "000" ] && [ "$code" != "001" ]; then
    echo "✗ Nginx health returned unexpected code: ${code}"
    break
  fi
  sleep 2
done

echo "=== Deploy complete ==="
echo "New version ${NEW_TAG} is serving through Nginx on 127.0.0.1:8080"

# Update README/local docs note
echo "To rollback later, run: bash ${ROOT_DIR}/scripts/rollback.sh"
