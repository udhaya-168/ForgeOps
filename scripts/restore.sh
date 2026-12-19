#!/usr/bin/env bash
# ForgeOps restore and restore-test tooling.
#
# Usage:
#   restore.sh verify <backup-dir>
#       Check SHA256SUMS and archive integrity. Read-only.
#
#   restore.sh test-db <backup-dir>
#       Restore the PostgreSQL dump into a scratch database, compare it with
#       the live database, then drop the scratch database. Safe: production
#       data is never touched.
#
#   restore.sh restore-db <backup-dir> --yes
#       Restore the PostgreSQL dump over the live forgeops database.
#       Destructive: requires --yes and stops the API first.
#
#   restore.sh restore-gitea <backup-dir> --yes
#       Stop Gitea, restore its data/config volumes, restart it.
#
#   restore.sh restore-jenkins <backup-dir> --yes
#       Stop Jenkins, restore its home directory, restart it.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
JENKINS_HOME_DIR="${JENKINS_HOME:-/tmp/opencode/forgeops-jenkins-home}"
PG_CONTAINER="forgeops-postgres"
PG_USER="${POSTGRES_USER:-forgeops}"
PG_DB="${POSTGRES_DB:-forgeops}"
SCRATCH_DB="forgeops_restore_test"
GITEA_DATA_VOLUME="gitea_forgeops-gitea-data"
GITEA_CONFIG_VOLUME="gitea_forgeops-gitea-config"

usage() { sed -n '2,24p' "${BASH_SOURCE[0]}"; exit 2; }
[ $# -ge 2 ] || usage
MODE="$1"
BACKUP_DIR="$2"
shift 2

CONFIRM=false
for arg in "$@"; do
  case "${arg}" in
    --yes) CONFIRM=true ;;
    *) echo "Unknown argument: ${arg}" >&2; usage ;;
  esac
done

[ -d "${BACKUP_DIR}" ] || { echo "ERROR: ${BACKUP_DIR} is not a directory" >&2; exit 1; }

require_yes() {
  if [ "${CONFIRM}" != true ]; then
    echo "ERROR: this operation overwrites live data. Re-run with --yes." >&2
    exit 1
  fi
}

dump_file() {
  local f
  f="$(find "${BACKUP_DIR}" -maxdepth 1 -name "postgres-${PG_DB}.sql.gz" | head -n1)"
  [ -n "${f}" ] || { echo "ERROR: no PostgreSQL dump in ${BACKUP_DIR}" >&2; exit 1; }
  echo "${f}"
}

verify_backup() {
  echo "==> Verifying ${BACKUP_DIR}"
  ( cd "${BACKUP_DIR}" && sha256sum -c SHA256SUMS --quiet ) || { echo "CHECKSUM FAILED" >&2; exit 1; }
  local archive
  for archive in "${BACKUP_DIR}"/*.tar.gz; do
    tar -tzf "${archive}" >/dev/null || { echo "TAR FAILED: ${archive}" >&2; exit 1; }
  done
  gzip -t "$(dump_file)" || { echo "DUMP FAILED" >&2; exit 1; }
  echo "OK: checksums, archives and dump are valid"
}

case "${MODE}" in
  verify)
    verify_backup
    ;;

  test-db)
    verify_backup
    echo "==> Restoring into scratch database ${SCRATCH_DB}"
    podman exec "${PG_CONTAINER}" psql -U "${PG_USER}" -d postgres -q \
      -c "DROP DATABASE IF EXISTS ${SCRATCH_DB}" \
      -c "CREATE DATABASE ${SCRATCH_DB}" \
      || { echo "ERROR: could not create scratch database" >&2; exit 1; }

    cleanup() { podman exec "${PG_CONTAINER}" psql -U "${PG_USER}" -d postgres -q -c "DROP DATABASE IF EXISTS ${SCRATCH_DB}" >/dev/null 2>&1 || true; }
    trap cleanup EXIT

    gunzip -c "$(dump_file)" | podman exec -i "${PG_CONTAINER}" psql -U "${PG_USER}" -d "${SCRATCH_DB}" -q -v ON_ERROR_STOP=1 >/dev/null \
      || { echo "ERROR: restore failed" >&2; exit 1; }

    live_tables="$(podman exec "${PG_CONTAINER}" psql -U "${PG_USER}" -d "${PG_DB}" -tAc "select count(*) from information_schema.tables where table_schema='public'")"
    test_tables="$(podman exec "${PG_CONTAINER}" psql -U "${PG_USER}" -d "${SCRATCH_DB}" -tAc "select count(*) from information_schema.tables where table_schema='public'")"
    live_tasks="$(podman exec "${PG_CONTAINER}" psql -U "${PG_USER}" -d "${PG_DB}" -tAc "select count(*) from tasks")"
    test_tasks="$(podman exec "${PG_CONTAINER}" psql -U "${PG_USER}" -d "${SCRATCH_DB}" -tAc "select count(*) from tasks")"

    echo "tables: live=${live_tables} restored=${test_tables}"
    echo "tasks:  live=${live_tasks} restored=${test_tasks}"
    if [ "${live_tables}" != "${test_tables}" ] || [ "${live_tasks}" != "${test_tasks}" ]; then
      echo "ERROR: restored data does not match the live database" >&2
      exit 1
    fi
    echo "OK: scratch restore matches the live database; scratch database will be dropped"
    ;;

  restore-db)
    require_yes
    verify_backup
    echo "==> Stopping API to release database connections"
    podman stop forgeops-api >/dev/null 2>&1 || true
    echo "==> Restoring ${PG_DB} (this overwrites current data)"
    gunzip -c "$(dump_file)" | podman exec -i "${PG_CONTAINER}" psql -U "${PG_USER}" -d "${PG_DB}" -q -v ON_ERROR_STOP=1 >/dev/null \
      || { echo "ERROR: restore failed; API left stopped for investigation" >&2; exit 1; }
    podman start forgeops-api >/dev/null
    echo "OK: database restored and API restarted"
    ;;

  restore-gitea)
    require_yes
    verify_backup
    echo "==> Stopping Gitea"
    podman stop forgeops-gitea >/dev/null
    data_path="$(podman volume inspect -f '{{.Mountpoint}}' "${GITEA_DATA_VOLUME}")"
    config_path="$(podman volume inspect -f '{{.Mountpoint}}' "${GITEA_CONFIG_VOLUME}")"
    echo "==> Restoring Gitea volumes"
    # Volume files belong to mapped sub-UIDs; operate inside the user namespace.
    podman unshare find "${data_path}" -mindepth 1 -delete
    podman unshare find "${config_path}" -mindepth 1 -delete
    podman unshare tar -xzf "${BACKUP_DIR}/gitea-data.tar.gz" -C "$(dirname "${data_path}")" --strip-components=1 \
      && podman unshare tar -xzf "${BACKUP_DIR}/gitea-config.tar.gz" -C "$(dirname "${config_path}")" --strip-components=1 \
      || { echo "ERROR: extract failed; Gitea left stopped" >&2; exit 1; }
    podman start forgeops-gitea >/dev/null
    echo "OK: Gitea restored and restarted"
    ;;

  restore-jenkins)
    require_yes
    verify_backup
    echo "==> Stopping Jenkins"
    podman stop forgeops-jenkins >/dev/null
    echo "==> Restoring Jenkins home (current home is moved aside)"
    if [ -d "${JENKINS_HOME_DIR}" ]; then
      mv "${JENKINS_HOME_DIR}" "${JENKINS_HOME_DIR}.pre-restore.$(date +%Y%m%dT%H%M%S)"
    fi
    mkdir -p "$(dirname "${JENKINS_HOME_DIR}")"
    tar -xzf "${BACKUP_DIR}/jenkins-home.tar.gz" -C "$(dirname "${JENKINS_HOME_DIR}")" \
      || { echo "ERROR: extract failed; Jenkins left stopped" >&2; exit 1; }
    podman start forgeops-jenkins >/dev/null
    echo "OK: Jenkins restored and restarted (previous home kept aside)"
    ;;

  *)
    usage
    ;;
esac
