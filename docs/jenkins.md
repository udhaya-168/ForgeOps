# Phase 6 — Jenkins CI/CD

## Concept

Continuous Integration means every push is automatically checked out, tested,
and validated. A declarative pipeline describes those steps as code
(`ci/Jenkinsfile`), so the pipeline is versioned alongside the application.

## Architecture

```text
Gitea push → webhook → Jenkins (127.0.0.1:8082) → Podman socket
                                  ├─ test Task API, Platform API, portal
                                  ├─ build three OCI images
                                  ├─ secret scan + image scans
                                  └─ deploy + health verify
```

| File | Purpose |
|---|---|
| `containers/jenkins/Containerfile` | Jenkins LTS + Podman 3.4.4 client + plugins |
| `containers/jenkins/compose.yml` | Rootless Jenkins with Podman socket and shared home |
| `containers/jenkins/init.groovy.d/01-setup.groovy` | One executor, authenticated admin, Gitea and webhook credentials, pipeline job |
| `ci/Jenkinsfile` | Checkout → test all apps → build/scan images → deploy → verify |
| `scripts/jenkins-setup.sh` | Creates the Gitea webhook using `JENKINS_WEBHOOK_TOKEN` |

## Implementation details

The Podman client inside Jenkins must match the host service API version
(3.4.4), so the image uses Ubuntu 22.04 packages rather than a newer Alpine
client. Jenkins runs as container root, which maps to the unprivileged host
user under rootless Podman, so it can open the host socket.

`JENKINS_HOME` is bind-mounted at the **same absolute path** on host and
container. The remote Podman service resolves volume paths on the host, so
`"$WORKSPACE/app"` must exist at that path on both sides.

Gitea only accepts `gogs`-format webhooks in this version. The Jenkins
`gogs` plugin is no longer published, so the pipeline uses the maintained
`generic-webhook-trigger` plugin with credential ID `forgeops-webhook-token`.

### Authentication baseline (Phase 01.1)

Jenkins no longer runs with `AuthorizationStrategy.Unsecured()`. The entrypoint
and init script require `JENKINS_ADMIN_USER`, `JENKINS_ADMIN_PASSWORD`,
`GITEA_ADMIN_USER`, `GITEA_ADMIN_PASSWORD`, `JENKINS_WEBHOOK_TOKEN`, and
`POSTGRES_PASSWORD`; there are no fallback defaults. The init script creates or
updates the local admin account, disables anonymous read, and stores the Gitea
login and webhook token as Jenkins credentials. The Jenkinsfile references only
the credential ID `forgeops-webhook-token`. Live Jenkins re-verification is
deferred to the container foundation milestone because the stack was stopped
during Phase 01.1.

### CI baseline (Phase 01.4)

The declarative pipeline now covers all runtime components:

1. **Test Task API:** `app` tests in `node:22-alpine`.
2. **Test Platform API:** Platform API pytest suite in `python:3.12-slim`.
3. **Test Web:** portal Vitest suite in `node:22-alpine`.
4. **Build images:** Task API, Platform API, and portal images tagged
   `ci-${BUILD_NUMBER}`.
5. **Secret scan:** `scripts/security-scan.sh secrets` exports tracked and
   non-ignored files to a temporary tree before scanning, so local gitignored
   `.env` files never enter the scanner container.
6. **Image scan:** Trivy `CRITICAL` gate runs on all three CI images.
7. **Deploy and Verify:** compose receives `POSTGRES_PASSWORD`,
   `FORGEOPS_JWT_SECRET`, and `FORGEOPS_ADMIN_PASSWORD` from the Jenkins
   controller environment. The verify stage checks the built portal page,
   Task API `/health` and `/tasks`, and Platform API `/readyz`.

`containers/jenkins/compose.yml` requires `FORGEOPS_JWT_SECRET` and
`FORGEOPS_ADMIN_PASSWORD` in addition to the earlier credentials, and
`init.groovy.d/01-setup.groovy` fails startup when any required variable is
missing. No secret values are stored in `ci/Jenkinsfile`.

Live Jenkins verification is deferred until the verified local `main` branch is
pushed to Gitea and Jenkins is started with the required runtime secrets. The
equivalent stage commands and scans are verified locally during Phase 01.4.

## Practical commands

Export the required local credentials (use your own strong values) before
starting Jenkins or running the setup script:

```bash
: "${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD}"
: "${FORGEOPS_JWT_SECRET:?set FORGEOPS_JWT_SECRET}"
: "${FORGEOPS_ADMIN_PASSWORD:?set FORGEOPS_ADMIN_PASSWORD}"
: "${GITEA_ADMIN_PASSWORD:?set GITEA_ADMIN_PASSWORD}"
: "${JENKINS_ADMIN_PASSWORD:?set JENKINS_ADMIN_PASSWORD}"
: "${JENKINS_WEBHOOK_TOKEN:?set JENKINS_WEBHOOK_TOKEN}"
export JENKINS_ADMIN_USER="${JENKINS_ADMIN_USER:-admin}"

cd containers/jenkins
podman-compose -f compose.yml build
podman-compose -f compose.yml up -d
curl -fsS -u "${JENKINS_ADMIN_USER}:${JENKINS_ADMIN_PASSWORD}" \
  http://127.0.0.1:8082/job/forgeops-pipeline/api/json | python3 -m json.tool

cd ../..
./scripts/jenkins-setup.sh

# First run registers the webhook trigger:
curl -fsS -u "${JENKINS_ADMIN_USER}:${JENKINS_ADMIN_PASSWORD}" \
  -X POST http://127.0.0.1:8082/job/forgeops-pipeline/build
curl -fsS -u "${JENKINS_ADMIN_USER}:${JENKINS_ADMIN_PASSWORD}" \
  http://127.0.0.1:8082/job/forgeops-pipeline/1/api/json | python3 -m json.tool
curl -fsS -u "${JENKINS_ADMIN_USER}:${JENKINS_ADMIN_PASSWORD}" \
  http://127.0.0.1:8082/job/forgeops-pipeline/1/consoleText | tail -n 30
```

## Testing performed

- Jenkins 2.541.3 started; init script created one executor, the
  `gitea-credentials` credential, and the `forgeops-pipeline` job
- Plugins installed: `workflow-aggregator`, `git`, `credentials`,
  `generic-webhook-trigger`
- Gitea webhook created with gogs payload to
  `http://127.0.0.1:8082/generic-webhook-trigger/invoke` using the
  `forgeops-webhook-token` credential (Phase 01.1 replaced the former static
  token)
- After allowing the loopback target in Gitea, a normal push to Gitea main
  auto-triggered build 5 with cause `Triggered by Gitea push`
- Phase 01.1 static verification (2026-12-20): shell scripts pass `bash -n`,
  compose/Ansible YAML parses, and the Jenkins entrypoint exits non-zero when
  required credentials are missing; live authenticated Jenkins runs are
  deferred until the stack is started in the container foundation milestone
- Pipeline build 3 result: **SUCCESS** — 15 tests passed (3 skipped in memory
  mode), image tagged `forgeops-task-api:ci-3`, stack deployed, `/health` and
  `/tasks` verified through Nginx
- Phase 01.4 verification (2026-12-20): CI stage commands ran in ephemeral
  Podman containers against a clean exported tree — Task API 15 passed / 3
  optional PostgreSQL tests skipped, Platform API 70 passed / 1 skipped, web
  20 passed; Gitleaks scanned only tracked/non-ignored files with no leaks
  (local `.env` files excluded) and failed on the canary; Trivy `CRITICAL`
  scans passed for all three existing `0.1.0` images; Jenkins compose config
  validated with required-secret guards. Live Jenkins execution is deferred
  until verified `main` is pushed to Gitea and Jenkins is started.
- Earlier failures taught two lessons: Podman 3.4 needs an explicit `--remote`
  flag (now handled by a PATH wrapper), and declarative trigger/option names
  are case-sensitive (`GenericTrigger`)

## Troubleshooting

| Symptom | Likely cause | Diagnosis |
|---|---|---|
| `server API version is too old` | Podman client newer than 3.4.4 | Use Ubuntu 22.04 client in the Jenkins image |
| `permission denied` on socket | Wrong container UID or XDG path | Container root maps to host user; mount socket at `/run/podman/podman.sock` |
| `No valid crumb` | CSRF token missing | Use cookie jar + crumb for script console calls |
| Build cannot find `$WORKSPACE/app` | Jenkins home not mounted at same host path | Check `JENKINS_HOME` in compose |
| Jenkins exits at startup with `... is required` | Runtime secret missing from Jenkins compose environment | Export `FORGEOPS_JWT_SECRET`, `FORGEOPS_ADMIN_PASSWORD`, and the other required variables before starting Jenkins |
| Secret scan finds ignored `.env` file | Old scanner mounted the raw repository | Ensure `scripts/security-scan.sh` uses the temporary Git-exported tree |
| Webhook 404 | Trigger not registered yet | Run the pipeline once manually |
| Gitea log: `webhook can only call allowed HTTP servers` | Loopback target blocked | Set `GITEA__webhook__ALLOWED_HOST_LIST=127.0.0.1` and restart Gitea |
| Plugin security warnings | Transitive plugin advisories | Pin or update plugins before any non-local use |

## Interview preparation

**Beginner:** What is the difference between CI and CD?  
**Answer:** CI automatically validates every change; CD automatically delivers
a validated change to an environment.

**Intermediate:** Why define the pipeline in a Jenkinsfile?  
**Answer:** It is versioned, reviewable, and reproducible; the job itself only
needs to know where to find it.

**Advanced:** Why must the Podman client and service API versions match?  
**Answer:** The REST API is not guaranteed backward compatible. A newer client
can reject an older server, so this image deliberately uses the host's version.

**Scenario:** A webhook is delivered but no build starts. What do you check?  
**Answer:** Webhook delivery log in Gitea, the trigger token, whether the
pipeline has run at least once, and Jenkins system logs.
