#!/usr/bin/env bash
# ForgeOps backup: PostgreSQL, Gitea, Jenkins configuration and the Git repo.
#
# Usage: backup.sh [--no-quiesce]
#
#   --no-quiesce  Back up Gitea and Jenkins while they run. Faster, but the
#                 file archive is only crash-consistent. The default stops
#                 each service for a few seconds so the archive is consistent.
#
# Environment:
#   FORGEOPS_BACKUP_DIR   Backup root (default: <repo>/backups)
#   BACKUP_RETENTION      Number of timestamped backups to keep (default: 7)
#
# Guarantees:
#   - Timestamped directory per run; an existing backup is never overwritten.
#   - Every archive is integrity-checked before the run is declared successful.
#   - SHA256SUMS + manifest are written for every backup.
#   - Retention only removes backups beyond the retention count, and never
#     removes the newest one.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKUP_ROOT="${FORGEOPS_BACKUP_DIR:-${ROOT_DIR}/backups}"
RETENTION="${BACKUP_RETENTION:-7}"
QUIESCE=true

for arg in "$@"; do
  case "${arg}" in
    --no-quiesce) QUIESCE=false ;;
    -h|--help) sed -n '2,20p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) echo "Unknown argument: ${arg}" >&2; exit 2 ;;
  esac
done

STAMP="$(date +%Y%m%dT%H%M%S)"
DEST="${BACKUP_ROOT}/${STAMP}"
LOG="${BACKUP_ROOT}/backup.log"
JENKINS_HOME_DIR="${JENKINS_HOME:-/tmp/opencode/forgeops-jenkins-home}"
GITEA_DATA_VOLUME="gitea_forgeops-gitea-data"
GITEA_CONFIG_VOLUME="gitea_forgeops-gitea-config"
PG_CONTAINER="forgeops-postgres"
PG_USER="${POSTGRES_USER:-forgeops}"
PG_DB="${POSTGRES_DB:-forgeops}"

QUIESCED=()

restart_quiesced() {
  local c
  for c in "${QUIESCED[@]:-}"; do
    [ -n "${c}" ] && podman start "${c}" >/dev/null 2>&1 || true
  done
}
trap restart_quiesced EXIT

log() {
  echo "$(date -Is) $*" | tee -a "${LOG}"
}

fail() {
  log "BACKUP FAILED: $*"
  echo "Partial backup left at ${DEST} for inspection" >&2
  exit 1
}

quiesce() {
  local container="$1"
  if [ "${QUIESCE}" != true ]; then
    log "hot backup (no quiesce) for ${container}"
    return 0
  fi
  if [ "$(podman inspect -f '{{.State.Running}}' "${container}" 2>/dev/null)" = "true" ]; then
    log "stopping ${container} for a consistent archive"
    podman stop "${container}" >/dev/null
    QUIESCED+=("${container}")
  fi
}

# --- Preflight -------------------------------------------------------------
podman container exists "${PG_CONTAINER}" || { echo "ERROR: ${PG_CONTAINER} not found" >&2; exit 1; }
[ -d "${JENKINS_HOME_DIR}" ] || { echo "ERROR: Jenkins home ${JENKINS_HOME_DIR} not found" >&2; exit 1; }

mkdir -p "${BACKUP_ROOT}" "${DEST}"
chmod 700 "${BACKUP_ROOT}" "${DEST}"

log "=== backup started: ${DEST} (quiesce=${QUIESCE}) ==="

# --- PostgreSQL logical dump ----------------------------------------------
log "dumping PostgreSQL ${PG_DB}"
podman exec "${PG_CONTAINER}" pg_dump -U "${PG_USER}" -d "${PG_DB}" \
  | gzip > "${DEST}/postgres-${PG_DB}.sql.gz" \
  || fail "pg_dump"
gzip -t "${DEST}/postgres-${PG_DB}.sql.gz" || fail "postgres dump gzip integrity"
gunzip -c "${DEST}/postgres-${PG_DB}.sql.gz" | head -n 5 | grep -q "PostgreSQL database dump" \
  || fail "postgres dump header missing"

# --- Gitea data and configuration ----------------------------------------
GITEA_DATA_PATH="$(podman volume inspect -f '{{.Mountpoint}}' "${GITEA_DATA_VOLUME}")" || fail "gitea data volume"
GITEA_CONFIG_PATH="$(podman volume inspect -f '{{.Mountpoint}}' "${GITEA_CONFIG_VOLUME}")" || fail "gitea config volume"
quiesce forgeops-gitea
log "archiving Gitea data"
# Gitea's volume files are owned by mapped sub-UIDs, so the archive is created
# inside the user namespace where those UIDs are readable.
podman unshare tar -czf "${DEST}/gitea-data.tar.gz" -C "$(dirname "${GITEA_DATA_PATH}")" "$(basename "${GITEA_DATA_PATH}")" \
  || fail "gitea data tar"
log "archiving Gitea configuration"
podman unshare tar -czf "${DEST}/gitea-config.tar.gz" -C "$(dirname "${GITEA_CONFIG_PATH}")" "$(basename "${GITEA_CONFIG_PATH}")" \
  || fail "gitea config tar"

# --- Jenkins configuration ------------------------------------------------
# Workspace, war, plugins, updates and caches are excluded: they are large and
# rebuildable. Jobs, users, secrets and configuration are kept.
quiesce forgeops-jenkins
log "archiving Jenkins configuration"
tar -czf "${DEST}/jenkins-home.tar.gz" \
  --exclude=workspace --exclude=war --exclude=plugins \
  --exclude=updates --exclude=caches --exclude='*.log' --exclude=logs \
  -C "$(dirname "${JENKINS_HOME_DIR}")" "$(basename "${JENKINS_HOME_DIR}")" \
  || fail "jenkins home tar"

restart_quiesced
QUIESCED=()

# --- Git repository (source + history) ------------------------------------
log "creating Git bundle"
git -C "${ROOT_DIR}" bundle create "${DEST}/forgeops-repo.bundle" --all >/dev/null \
  || fail "git bundle"
git -C "${ROOT_DIR}" bundle verify "${DEST}/forgeops-repo.bundle" >/dev/null 2>&1 \
  || fail "git bundle verify"

# --- Integrity + manifest -------------------------------------------------
for archive in "${DEST}"/*.tar.gz; do
  tar -tzf "${archive}" >/dev/null || fail "tar integrity: ${archive}"
done

{
  echo "backup: ${STAMP}"
  echo "host: $(hostname)"
  echo "user: $(id -un)"
  echo "git_head: $(git -C "${ROOT_DIR}" rev-parse HEAD)"
  echo "git_branch: $(git -C "${ROOT_DIR}" rev-parse --abbrev-ref HEAD)"
  echo "quiesce: ${QUIESCE}"
  echo "contents:"
  echo "  postgres-${PG_DB}.sql.gz  - logical pg_dump of ${PG_DB}"
  echo "  gitea-data.tar.gz        - ${GITEA_DATA_VOLUME}"
  echo "  gitea-config.tar.gz      - ${GITEA_CONFIG_VOLUME}"
  echo "  jenkins-home.tar.gz      - Jenkins config (no workspace/plugins/war)"
  echo "  forgeops-repo.bundle     - full Git history (all refs)"
} > "${DEST}/manifest.txt"

( cd "${DEST}" && find . -maxdepth 1 -type f ! -name SHA256SUMS -printf '%f\n' | sort | xargs sha256sum > SHA256SUMS )
chmod 600 "${DEST}"/*

# --- Retention ------------------------------------------------------------
mapfile -t old < <(find "${BACKUP_ROOT}" -maxdepth 1 -mindepth 1 -type d -name '20*T*' | sort -r | tail -n +"$((RETENTION + 1))")
for dir in "${old[@]:-}"; do
  [ -n "${dir}" ] || continue
  rm -rf -- "${dir}"
  log "retention: removed ${dir}"
done

SIZE="$(du -sh "${DEST}" | cut -f1)"
log "=== backup complete: ${DEST} (${SIZE}) ==="
