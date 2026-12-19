#!/usr/bin/env bash
# Blue-green deployment for ForgeOps.
#
# Workflow:
#   1. Build a versioned API image.
#   2. Start a candidate container on the standby port (api_blue).
#   3. Health-check the candidate directly (never through Nginx, otherwise an
#      old healthy backend could produce a false positive).
#   4. If healthy, swap the api_green/api_blue ports in nginx.conf and reload.
#   5. Verify traffic through Nginx.
#   6. If unhealthy, remove the candidate and leave the platform untouched.
#
# The previous backend container is kept running after promotion so
# scripts/rollback.sh can switch traffic back instantly.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_DIR="${ROOT_DIR}/app"
NGINX_CONF="${ROOT_DIR}/containers/nginx/nginx.conf"
RELEASE_LOG="${ROOT_DIR}/deployment/releases.log"
CANDIDATE_NAME="forgeops-api-candidate"
HEALTH_RETRIES="${HEALTH_RETRIES:-30}"
HEALTH_DELAY="${HEALTH_DELAY:-2}"

mkdir -p "$(dirname "${RELEASE_LOG}")"

log_release() {
  echo "$(date -Is) $*" | tee -a "${RELEASE_LOG}"
}

# Read a port from an upstream block, e.g. api_green -> 3000.
upstream_port() {
  awk "/upstream $1 /,/}/" "${NGINX_CONF}" \
    | grep -oE '127\.0\.0\.1:[0-9]+' | head -n1 | cut -d: -f2
}

# Swap the ports in api_green and api_blue in place.
swap_upstreams() {
  local green="$1" blue="$2" tmp
  tmp="$(mktemp)"
  sed -e "s/127.0.0.1:${green}/127.0.0.1:__A__/" \
      -e "s/127.0.0.1:${blue}/127.0.0.1:__B__/" \
      "${NGINX_CONF}" \
    | sed -e "s/127.0.0.1:__A__/127.0.0.1:${blue}/" \
          -e "s/127.0.0.1:__B__/127.0.0.1:${green}/" > "${tmp}"
  mv "${tmp}" "${NGINX_CONF}"
}

GREEN_PORT="$(upstream_port api_green)"
BLUE_PORT="$(upstream_port api_blue)"

if [ -z "${GREEN_PORT}" ] || [ -z "${BLUE_PORT}" ] || [ "${GREEN_PORT}" = "${BLUE_PORT}" ]; then
  echo "ERROR: could not read distinct upstream ports from ${NGINX_CONF}" >&2
  exit 1
fi

VERSION="${1:-ci-$(date +%Y%m%d%H%M%S)}"
NEW_TAG="forgeops-task-api:${VERSION}"

echo "=== Blue-green deploy ==="
echo "Serving (green): ${GREEN_PORT}   Standby (blue): ${BLUE_PORT}"
echo "New image:       ${NEW_TAG}"

echo "-> Building image"
podman build -q -t "${NEW_TAG}" -f "${APP_DIR}/Containerfile" "${APP_DIR}" >/dev/null
echo "   built ${NEW_TAG}"

echo "-> Removing any stale candidate"
podman stop "${CANDIDATE_NAME}" >/dev/null 2>&1 || true
podman rm "${CANDIDATE_NAME}" >/dev/null 2>&1 || true

echo "-> Starting candidate on 127.0.0.1:${BLUE_PORT}"
podman run -d \
  --name "${CANDIDATE_NAME}" \
  --network host \
  -e PORT="${BLUE_PORT}" \
  -e HOST=127.0.0.1 \
  -e NODE_ENV=production \
  -e DB_DRIVER=postgres \
  -e "DATABASE_URL=postgres://${POSTGRES_USER:-forgeops}:${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}@127.0.0.1:5432/${POSTGRES_DB:-forgeops}" \
  "${NEW_TAG}" >/dev/null

echo "-> Health-checking candidate at 127.0.0.1:${BLUE_PORT}/health"
HEALTHY=false
for i in $(seq 1 "${HEALTH_RETRIES}"); do
  code="$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:${BLUE_PORT}/health" || true)"
  if [ "${code}" = "200" ]; then
    HEALTHY=true
    echo "   healthy after ${i} checks"
    break
  fi
  sleep "${HEALTH_DELAY}"
done

if [ "${HEALTHY}" != true ]; then
  echo "-> Candidate unhealthy; collecting logs and discarding it"
  podman logs --tail 20 "${CANDIDATE_NAME}" || true
  podman stop "${CANDIDATE_NAME}" >/dev/null 2>&1 || true
  podman rm "${CANDIDATE_NAME}" >/dev/null 2>&1 || true
  log_release "DEPLOY FAILED ${NEW_TAG} candidate_port=${BLUE_PORT} (platform unchanged)"
  exit 1
fi

echo "-> Promoting: swapping upstreams ${GREEN_PORT} <-> ${BLUE_PORT}"
swap_upstreams "${GREEN_PORT}" "${BLUE_PORT}"

if ! podman exec forgeops-nginx nginx -t >/dev/null 2>&1; then
  echo "-> Nginx config invalid; reverting upstream swap"
  swap_upstreams "${GREEN_PORT}" "${BLUE_PORT}"
  podman stop "${CANDIDATE_NAME}" >/dev/null 2>&1 || true
  podman rm "${CANDIDATE_NAME}" >/dev/null 2>&1 || true
  log_release "DEPLOY FAILED ${NEW_TAG} nginx_config_invalid (platform unchanged)"
  exit 1
fi

podman exec forgeops-nginx nginx -s reload >/dev/null
echo "   Nginx reloaded"

echo "-> Verifying through Nginx (127.0.0.1:8080)"
for i in $(seq 1 15); do
  code="$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8080/health || true)"
  if [ "${code}" = "200" ]; then
    echo "   verified after ${i} checks"
    log_release "DEPLOY OK ${NEW_TAG} serving_port=${BLUE_PORT} previous_port=${GREEN_PORT}"
    echo "=== Deploy complete: ${NEW_TAG} is serving through Nginx ==="
    echo "Run scripts/rollback.sh to return to the previous backend."
    exit 0
  fi
  sleep 1
done

echo "-> Verification failed; rolling back automatically"
swap_upstreams "${GREEN_PORT}" "${BLUE_PORT}" 2>/dev/null || true
podman exec forgeops-nginx nginx -s reload >/dev/null 2>&1 || true
podman stop "${CANDIDATE_NAME}" >/dev/null 2>&1 || true
podman rm "${CANDIDATE_NAME}" >/dev/null 2>&1 || true
log_release "DEPLOY FAILED ${NEW_TAG} post_promotion_verify (rolled back)"
exit 1
