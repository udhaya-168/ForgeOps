#!/bin/bash
set -euo pipefail

JENKINS_HOME="${JENKINS_HOME:-/var/jenkins_home}"
PORT="${JENKINS_HTTP_PORT:-8082}"
# Loopback only by default. Set JENKINS_LISTEN_ADDRESS=0.0.0.0 to expose it.
LISTEN_ADDRESS="${JENKINS_LISTEN_ADDRESS:-127.0.0.1}"

required_vars=(
  JENKINS_ADMIN_USER
  JENKINS_ADMIN_PASSWORD
  GITEA_ADMIN_USER
  GITEA_ADMIN_PASSWORD
  JENKINS_WEBHOOK_TOKEN
  POSTGRES_PASSWORD
)
for var in "${required_vars[@]}"; do
  if [[ -z "${!var:-}" ]]; then
    echo "ERROR: ${var} must be set; Jenkins has no default credentials." >&2
    exit 1
  fi
done

mkdir -p "${JENKINS_HOME}/plugins" "${JENKINS_HOME}/init.groovy.d"

# The official image copies refs into JENKINS_HOME at startup. Do the same here
# so preinstalled plugins and initialization scripts are applied on first run.
cp -rn /usr/share/jenkins/ref/plugins/. "${JENKINS_HOME}/plugins/" 2>/dev/null || true
cp -n /usr/share/jenkins/ref/init.groovy.d/*.groovy "${JENKINS_HOME}/init.groovy.d/" 2>/dev/null || true

exec java ${JAVA_OPTS:-} -Djenkins.install.runSetupWizard=false \
  -jar /usr/share/jenkins/jenkins.war --httpPort="${PORT}" --httpListenAddress="${LISTEN_ADDRESS}"
