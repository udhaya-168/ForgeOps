#!/bin/bash
set -euo pipefail

JENKINS_HOME="${JENKINS_HOME:-/var/jenkins_home}"
PORT="${JENKINS_HTTP_PORT:-8082}"

mkdir -p "${JENKINS_HOME}/plugins" "${JENKINS_HOME}/init.groovy.d"

# The official image copies refs into JENKINS_HOME at startup. Do the same here
# so preinstalled plugins and initialization scripts are applied on first run.
cp -rn /usr/share/jenkins/ref/plugins/. "${JENKINS_HOME}/plugins/" 2>/dev/null || true
cp -n /usr/share/jenkins/ref/init.groovy.d/*.groovy "${JENKINS_HOME}/init.groovy.d/" 2>/dev/null || true

exec java ${JAVA_OPTS:-} -Djenkins.install.runSetupWizard=false \
  -jar /usr/share/jenkins/jenkins.war --httpPort="${PORT}"
