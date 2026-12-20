#!/usr/bin/env bash
# Run ForgeOps security gates locally or from CI.
# Usage: security-scan.sh [secrets|image|all] [target]
#   secrets <dir>   scan a directory (default: repository root)
#   image <tag>     scan an OCI image for CRITICAL vulnerabilities
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODE="${1:-all}"
TARGET="${2:-}"
REPORT_DIR="${ROOT_DIR}/security/reports"
mkdir -p "${REPORT_DIR}"

GITLEAKS_IMAGE="docker.io/zricethezav/gitleaks:v8.30.1"
TRIVY_IMAGE="docker.io/aquasec/trivy:0.77.0"

scan_secrets() {
  local source="${TARGET:-${ROOT_DIR}}"
  local export_dir status=0
  export_dir="$(mktemp -d "${TMPDIR:-/tmp}/forgeops-secret-scan.XXXXXX")"

  echo "==> Secret scan: ${source} (tracked and non-ignored files)"
  # Export only files Git would track so local gitignored secrets such as .env
  # files are never mounted into the scanner container.
  if git -C "${source}" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    while IFS= read -r -d '' file; do
      [[ -f "${source}/${file}" ]] || continue
      mkdir -p "${export_dir}/$(dirname "${file}")"
      cp -- "${source}/${file}" "${export_dir}/${file}"
    done < <(git -C "${source}" ls-files -z --cached --others --exclude-standard)
  else
    cp -a "${source}/." "${export_dir}/"
  fi

  podman run --rm \
    -v "${export_dir}:/scan:ro" \
    -v "${ROOT_DIR}/security/gitleaks.toml:/config/gitleaks.toml:ro" \
    -v "${REPORT_DIR}:/reports" \
    -w /scan \
    "${GITLEAKS_IMAGE}" \
    detect --source . --no-git --config /config/gitleaks.toml --redact \
      --report-format json --report-path /reports/gitleaks-report.json || status=$?

  rm -rf "${export_dir}"
  return "${status}"
}

scan_image() {
  local image="${TARGET:-localhost/forgeops-task-api:0.1.0}"
  local tar_file="${REPORT_DIR}/api-image.tar"
  echo "==> Image scan: ${image}"
  podman save -o "${tar_file}" "${image}"

  local status=0
  podman run --rm \
    -v "${REPORT_DIR}:/scan" \
    -w /scan \
    "${TRIVY_IMAGE}" \
    image --input api-image.tar --severity CRITICAL --exit-code 1 \
      --format json --output /scan/trivy-report.json || status=$?
  rm -f "${tar_file}"
  return "${status}"
}

case "${MODE}" in
  secrets) scan_secrets ;;
  image)   scan_image ;;
  all)
    scan_secrets
    scan_image
    ;;
  *)
    echo "Unknown mode: ${MODE}" >&2
    exit 2
    ;;
esac
