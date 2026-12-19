#!/usr/bin/env bash
# Roll back the last blue-green promotion.
#
# Swaps api_green/api_blue back in nginx.conf, reloads Nginx, verifies traffic,
# and only then removes the candidate container. Fails safely if verification
# does not pass (the candidate is kept so it can still serve).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NGINX_CONF="${ROOT_DIR}/containers/nginx/nginx.conf"
RELEASE_LOG="${ROOT_DIR}/deployment/releases.log"
CANDIDATE_NAME="forgeops-api-candidate"

mkdir -p "$(dirname "${RELEASE_LOG}")"

log_release() {
  echo "$(date -Is) $*" | tee -a "${RELEASE_LOG}"
}

upstream_port() {
  awk "/upstream $1 /,/}/" "${NGINX_CONF}" \
    | grep -oE '127\.0\.0\.1:[0-9]+' | head -n1 | cut -d: -f2
}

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

echo "=== Blue-green rollback ==="
echo "Serving (green): ${GREEN_PORT}   Previous (blue): ${BLUE_PORT}"

echo "-> Swapping upstreams back"
swap_upstreams "${GREEN_PORT}" "${BLUE_PORT}"

if ! podman exec forgeops-nginx nginx -t >/dev/null 2>&1; then
  echo "-> Nginx config invalid after swap; restoring"
  swap_upstreams "${GREEN_PORT}" "${BLUE_PORT}"
  exit 1
fi

podman exec forgeops-nginx nginx -s reload >/dev/null
echo "   Nginx reloaded"

echo "-> Verifying through Nginx"
for i in $(seq 1 15); do
  code="$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8080/health || true)"
  if [ "${code}" = "200" ]; then
    echo "   verified after ${i} checks"
    echo "-> Removing candidate container"
    podman stop "${CANDIDATE_NAME}" >/dev/null 2>&1 || true
    podman rm "${CANDIDATE_NAME}" >/dev/null 2>&1 || true
    log_release "ROLLBACK OK serving_port=${BLUE_PORT} retired_port=${GREEN_PORT}"
    echo "=== Rollback complete ==="
    exit 0
  fi
  sleep 1
done

log_release "ROLLBACK FAILED verify_port=${BLUE_PORT} (candidate kept)"
echo "ERROR: verification failed; candidate kept for investigation" >&2
exit 1
