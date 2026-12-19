#!/usr/bin/env bash
# ForgeOps read-only environment verification.
# Does not install software, change system configuration, start services,
# or write files.

set -uo pipefail

section() {
  printf '\n=== %s ===\n' "$1"
}

show() {
  printf '\n$ %s\n' "$*"
  "$@" 2>&1 || printf '[command exited with status %s]\n' "$?"
}

show_if_available() {
  local cmd="$1"
  shift
  if command -v "$cmd" >/dev/null 2>&1; then
    show "$cmd" "$@"
  else
    printf '\n$ %s -> not installed\n' "$cmd"
  fi
}

section "ForgeOps environment verification"
printf 'Mode: READ-ONLY\n'
printf 'No installs, no configuration changes, no services started, no files written.\n'
printf 'Time: %s\n' "$(date --iso-8601=seconds 2>/dev/null || date)"

section "Git state"
show git status --short --branch
show git log --oneline -n 3

section "Installed tool versions"
show_if_available git --version
show_if_available java -version
show_if_available podman --version
show_if_available podman-compose --version
show_if_available python3 --version
show_if_available node --version
show_if_available npm --version
show_if_available opencode --version

section "Tools expected in later phases"
show_if_available ansible --version
show_if_available terraform version
show_if_available kubectl version --client --short
show_if_available k3s --version
show_if_available jenkins --version
show_if_available trivy --version
show_if_available gitleaks version

section "Host resources"
show_if_available free -h
show_if_available uptime

if command -v lscpu >/dev/null 2>&1; then
  printf '\n$ lscpu | grep -E "Model name|CPU(s)|Thread|Core|Socket"\n'
  lscpu | grep -E 'Model name|CPU\(s\)|Thread|Core|Socket' || true
else
  printf '\n$ lscpu -> not installed\n'
fi

show_if_available df -h /

section "Listening ports"
if command -v ss >/dev/null 2>&1; then
  show ss -tulpen
else
  printf '\n$ ss -> not installed\n'
  printf 'ss belongs to iproute2. Do not install without approval.\n'
fi

section "Rootless Podman"
if command -v podman >/dev/null 2>&1; then
  rootless="$(podman info --format '{{.Host.Security.Rootless}}' 2>/dev/null || printf 'unknown')"
  printf 'Rootless: %s\n' "$rootless"
else
  printf 'Rootless: podman not installed\n'
fi

section "Podman container stats"
show_if_available podman stats --no-stream

section "Verification complete"
printf '%s\n' 'Review the output above. No files were changed.'
