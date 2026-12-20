#!/usr/bin/env bash
# Run an Ansible playbook from a containerized control node.
# No Ansible installation is needed on the host.
set -euo pipefail

: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PLAYBOOK="${1:-automation/ansible/playbooks/deploy.yml}"
shift || true

IMAGE="forgeops-ansible:1.0"
ANSIBLE_DIR="${ROOT_DIR}/automation/ansible"

if ! podman image exists "${IMAGE}"; then
  echo "==> Building Ansible control image"
  podman build -t "${IMAGE}" -f "${ANSIBLE_DIR}/Containerfile" "${ANSIBLE_DIR}"
fi

echo "==> Running ${PLAYBOOK}"
podman run --rm --network host \
  -v "${ROOT_DIR}:${ROOT_DIR}" \
  -w "${ROOT_DIR}" \
  -v /run/user/1000/podman/podman.sock:/run/podman/podman.sock \
  -e XDG_RUNTIME_DIR=/run \
  -e ANSIBLE_CONFIG="${ANSIBLE_DIR}/ansible.cfg" \
  -e POSTGRES_PASSWORD="${POSTGRES_PASSWORD}" \
  "${IMAGE}" \
  -i "${ANSIBLE_DIR}/inventory/hosts.ini" \
  -e "repo_root=${ROOT_DIR}" \
  "${PLAYBOOK}" "$@"
