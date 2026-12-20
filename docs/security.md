# Phase 8 — DevSecOps Security Integration

## Concept

DevSecOps moves security checks left, into the developer's normal workflow.
A finding that reaches production costs far more to fix than one caught in CI.
Two checks matter most here: **secret detection** (credentials accidentally
committed) and **image vulnerability scanning** (known CVEs in the artifact we
ship). Both are gates: a failure stops the pipeline before deployment.

## Architecture

```text
Jenkins → Gitleaks (repo files) ──fail──> stop
        → Trivy (built image) ──fail──> stop
        → Deploy ──> Verify
```

| File | Purpose |
|---|---|
| `security/gitleaks.toml` | Default rules plus a canary rule for gate testing |
| `scripts/security-scan.sh` | Reusable local/CI scanner with reports |
| `ci/Jenkinsfile` | `Secret scan` and `Image scan` stages before Deploy |
| `security/reports/` | Generated JSON reports (gitignored) |

## Phase 01.1 — Credential and session baseline

No passwords or tokens are stored in tracked compose files, scripts,
Jenkinsfiles, or frontend code. Local values come from environment variables or
gitignored `.env` files with mode `600`.

| Variable | Required | Rule |
|---|---|---|
| `FORGEOPS_JWT_SECRET` | yes | At least 32 random characters; no ephemeral fallback |
| `FORGEOPS_ADMIN_PASSWORD` | on first start | At least 12 characters; defaults rejected |
| `POSTGRES_PASSWORD` | yes | Required by compose stacks and helper scripts |
| `GITEA_ADMIN_PASSWORD` | yes | Required by Gitea/Jenkins setup |
| `GRAFANA_ADMIN_PASSWORD` | yes | Required by the monitoring stack |
| `JENKINS_ADMIN_USER` / `JENKINS_ADMIN_PASSWORD` | yes | Initial Jenkins login; anonymous access disabled |
| `JENKINS_WEBHOOK_TOKEN` | yes | Stored as Jenkins credential `forgeops-webhook-token` |

Generate local values with `openssl rand -hex 32` (JWT) or
`python3 -c 'import secrets; print(secrets.token_urlsafe(24))'` (passwords and
tokens), and never paste real values into tracked files or shell history on
shared machines. Rotate a value by generating a new one, updating the
environment or local `.env`, updating the dependent service account (for
example the platform `users` row or Gitea admin password), and restarting the
affected service. Jenkins re-syncs its Gitea and webhook credentials from the
environment on startup.

Jenkins uses `HudsonPrivateSecurityRealm` plus
`FullControlOnceLoggedInAuthorizationStrategy` with anonymous read disabled.
The Jenkinsfile references only the `forgeops-webhook-token` credential ID.
The Podman socket mount remains a documented local risk and is restricted by
loopback binding until a later phase changes the build model.

The portal no longer displays default credentials or has non-functional
password links. Protected routes require a token; signing out clears it.
Every API `401` clears the stored token and emits `forgeops:auth-expired`,
which `App` handles by redirecting to `/login`.

## Phase 01.2 — Database credential and migration baseline

- PostgreSQL is selected with `FORGEOPS_DATABASE_URL` and SQLite remains the
  local development/test fallback. The URL may embed a password, so it follows
  the same rules as other secrets: git-ignored `.env` or environment variables,
  mode `600`, never committed or printed.
- Schema changes are versioned SQL migrations for each dialect under
  `apps/platform-api/migrations/`. Applied versions are recorded in
  `schema_migrations`; startup applies pending migrations and
  `python -m app.migrate` provides an explicit operator command.
- `/readyz` verifies database connectivity and logs only the exception class
  on failure; `/healthz` remains a liveness-only probe. Neither endpoint exposes
  connection strings or credentials.

## Phase 01.3 — Portal container runtime baseline

- The portal is built in a multi-stage Node 22 image and served by Nginx from
  the same loopback entry point. Runtime credentials are not present in the
  static bundle.
- `platform-api` runs as non-root UID 1000 and uses `userns_mode: keep-id` only
  to access the rootless Podman socket mounted read/write; it is bound to
  loopback. Later phases add read-only directory mounts for release metadata,
  Nginx configuration, security reports, and backup inventory (see Phases 02.2
  and 02.3).
- `containers/.env` is gitignored, mode `600`, and loaded by
  `scripts/deploy-podman.sh`; `containers/.env.example` contains only empty
  placeholders. Both `.dockerignore` files exclude local env files from images.
- The PostgreSQL role password can be rotated in place with `ALTER ROLE`,
  keeping the named volume and existing Task API data.

## Phase 01.4 — CI secret-scan baseline

- `scripts/security-scan.sh secrets` builds a temporary export containing only
  tracked and non-ignored untracked files (`git ls-files --cached --others
  --exclude-standard`), then mounts that directory read-only into Gitleaks.
  Local gitignored `app/.env`, `apps/platform-api/.env`, and `containers/.env`
  files are never scanned or copied into the container.
- `security/gitleaks.toml` allowlists only the exact historical readiness-audit
  file and false-positive wording (`docs/reports/forgeops-phase13-readiness-audit.md`),
  using both path and match conditions. Default rules and the
  `forgeops-canary-secret` rule remain active; the canary still fails the gate.
- Jenkins scans the Task API, Platform API, and portal images with the Trivy
  `CRITICAL` gate and deploys with the required platform secrets supplied from
  the Jenkins runtime environment, never from the Jenkinsfile.
- Phase 01.4 verification (2026-12-20): repository Gitleaks scan reported no
  leaks with local `.env` files excluded; the canary file failed with exit 1;
  Trivy `CRITICAL` scans passed for `forgeops-task-api:0.1.0`,
  `forgeops-platform-api:0.1.0`, and `forgeops-portal:0.1.0`.

## Phase 02.1 — User management and audit controls

- User creation and updates are admin-only. Usernames are 3–64 characters
  (letters, digits, `.`, `_`, `-`) and unique case-insensitively; duplicate
  creation returns `409`. Passwords are 12–256 characters and hashed with the
  existing PBKDF2-HMAC-SHA256 scheme before storage.
- Responses, application logs, validation errors, and audit details never
  contain plaintext passwords or password hashes. Password resets are audited
  only as `password reset`.
- `PATCH /api/v1/users/{id}` can change role, active status, and password.
  The API refuses to demote or deactivate the last active administrator and
  refuses to let an administrator demote or deactivate their own account.
  Rejected attempts are recorded as `user.update` failures in the audit trail.
- Deactivation and role changes take effect on the next request because
  `get_current_user` reloads the user row from the database. Password reset
  does not revoke already-issued stateless JWTs; token revocation would need a
  token version or denylist in a later phase.
- Phase 02.1 verification (2026-12-20): Platform API 83 passed with 1 optional
  PostgreSQL test skipped, web 29 passed, the production Vite build succeeded,
  and the Gitleaks repository scan reported no leaks. Tests cover create/update
  flows, RBAC denials, duplicate conflicts, validation, last-admin/self-lockout
  protection, and audit records without password leakage.

## Phase 02.2 — Read-only registry and release visibility

- `GET /api/v1/registry/images` and `GET /api/v1/releases` are read-only and
  require the `viewer` role. No mutation, deploy, rollback, or delete actions
  are exposed by the portal or API.
- Podman image data is reduced to a safe allowlist (short ID, tags, creation
  time, size, container count/usage); labels and build history are discarded.
- Release files are read from server-configured paths, not request input:
  `FORGEOPS_RELEASE_LOG_PATH` and `FORGEOPS_NGINX_CONFIG_PATH`. Compose mounts
  the `deployment/` and `containers/nginx/` directories read-only into the
  platform API container.
- `deployment/releases.log` contains image tags, ports, outcomes, and short
  failure reasons — no credentials. Malformed lines and invalid timestamps are
  skipped without failing the endpoint, and missing files return an explicit
  unavailable/empty state.
- Phase 02.2 verification (2026-12-20): Platform API 95 passed with 1 optional
  PostgreSQL test skipped, web 36 passed, production Vite build succeeded,
  Compose config validated, and the Gitleaks repository scan reported no leaks.

## Phase 02.3 — Read-only security, backup and settings visibility

- `GET /api/v1/security/status`, `GET /api/v1/backup/runs`, and
  `GET /api/v1/settings` are read-only and require the `viewer` role. No scan
  execution, backup/restore, or settings mutation is exposed.
- Security endpoint returns only parsed configuration counts, the canary-rule
  flag, and report metadata/counts. Gitleaks rule expressions, report entries,
  vulnerable package details, and matched snippets never leave the server;
  malformed reports become `invalid`, missing files are reported as `missing`,
  and unreadable paths return `503`.
- Backup inventory restricts reads to configured `FORGEOPS_BACKUP_ROOT` (not
  request input), only considers timestamped `YYYYMMDDTHHMMSS` directories, and
  ignores symlinked directories, manifests, and files. It returns file names,
  counts, sizes, status, quiesce state, and branch/commit prefix; manifest
  `host`/`user` fields are never returned. Contents stay gitignored except
  `backups/.gitkeep`.
- Settings endpoint returns non-secret runtime fields and an integration
  endpoint map; URL userinfo, query strings, and fragments are stripped before
  returning URLs. JWT secrets, admin passwords, adapter tokens, and database
  URLs are never included.
- Compose mounts `security/` and `backups/` read-only into the platform API at
  `/app/security` and `/app/backups`.
- Phase 02.3 verification (2026-12-20): Platform API 113 passed with 1 optional
  PostgreSQL test skipped, web 46 passed, production Vite build succeeded,
  Compose config validated with all read-only mounts, real security/backup
  metadata parsed successfully, and the Gitleaks repository scan reported no
  leaks.

## Phase 03.1 — Guarded deploy and rollback actions

- The only mutating release endpoints are `POST /api/v1/releases/deploy` and
  `POST /api/v1/releases/rollback`. They require `developer` or `admin`;
  `viewer` tokens receive `403`. Both are disabled by default
  (`FORGEOPS_ACTIONS_ENABLED=false`) and Compose keeps them disabled because
  the Platform API container has read-only repository mounts and no host Podman
  CLI/scripts runtime.
- Requests must send a strict boolean `{"confirm": true}`. Deploy accepts an
  optional version validated against `^[A-Za-z0-9][A-Za-z0-9._-]*$` (max 64)
  and passed as a single argv element; no request value is interpolated into a
  shell. Script paths come from settings, not the request.
- Scripts run via `subprocess.run([...], shell=False)` with a bounded timeout
  (`FORGEOPS_ACTION_TIMEOUT_SECONDS`, default 300s), a single-flight lock, and
  inherited environment only. Script stdout/stderr go to `/dev/null` and are
  never returned, audited, or logged; responses and audit details contain only
  fixed, purpose-built outcome messages and an exit code. The child environment
  strips `FORGEOPS_*` API secrets while preserving script inputs such as
  `POSTGRES_*`. Unexpected exceptions become a generic failure.
- Every executed action records `release.deploy` or `release.rollback` in
  `audit_events` with actor, target (`version`, `auto`, or `standby`), outcome,
  safe detail, and client address. Missing confirmation, RBAC denials,
  disabled runtime (`503`), or a busy lock (`409`) do not run scripts.
- `GET /api/v1/releases/actions` exposes only enabled/busy flags, the caller's
  role, script availability, and whether deploy/rollback are currently allowed.
- Phase 03.1 verification (2026-12-20): Platform API 134 passed with 1 optional
  PostgreSQL test skipped, web 54 passed, production Vite build succeeded,
  Compose config validated with actions disabled, portal `nginx -t` passed,
  and the Gitleaks repository scan reported no leaks. Tests cover RBAC,
  strict confirmation, version validation, audit success/failure, timeout,
  lock contention, disabled actions, safe exception handling, and output
  non-disclosure. Live deploy/rollback scripts were not executed because the
  stack remains stopped; execution was verified with stub scripts and a fake
  runner.

## M01 — AI provider key protection

- Provider API keys are encrypted at rest with Fernet (AES + HMAC) in
  `app/secrets.py`. The encryption key is derived with SHA-256 from
  `FORGEOPS_AI_ENCRYPTION_SECRET` when provided, otherwise from
  `FORGEOPS_JWT_SECRET` (mandatory, 32+ random characters).
- API responses only expose `api_key_set` and a masked hint (`••••` plus the
  last four characters). The database stores ciphertext plus that hint.
- Keys are never logged and never sent to the browser. Tests use a canary key
  and assert it is absent from responses, logs and the stored ciphertext.
- Only administrators can read or change the configuration, including the
  connection test.
- Rotating the source secret invalidates existing ciphertext. Re-enter the key
  in Settings → AI provider after rotation.
- AI providers are external APIs only: no Ollama, local model server or GPU
  inference is installed or required.

## M10 — Local TLS

- Nginx serves the same portal and API routing over HTTPS on
  `127.0.0.1:8443` with TLS 1.2/1.3, alongside the existing HTTP listener on
  `127.0.0.1:8080` (kept for health checks and local tooling).
- A local CA and server certificate (SAN `127.0.0.1`, `localhost`) are
  generated per host with `openssl` and stored in `containers/nginx/tls/`,
  which is gitignored. The CA certificate is `containers/nginx/tls/ca.crt`;
  private keys never leave the host and are mode 600.
- Verification: `curl --cacert containers/nginx/tls/ca.crt https://127.0.0.1:8443/`
  returns 200; the same request without the CA is rejected.
- Regenerate after changing the host name or when the certificate expires
  (825 days for the server certificate).

## Policies

- **Secrets:** zero findings. Gitleaks uses its default rules plus a canary
  rule matching `TEST_SECRET_[0-9]{6}`.
- **Images:** zero CRITICAL CVEs. HIGH/MEDIUM are reported but do not block
  this local lab.

## Implementation details

Gitleaks runs with `--no-git` so it scans the checkout as plain files. That
keeps the gate fast and avoids false positives from historical test data.

Trivy scans an image tar exported from Podman. This avoids giving the scanner
access to the Podman socket. The tar is deleted after every run.

The app image initially failed the gate with CVE-2026-137199
(`cross-spawn` 7.0.6) inside npm bundled by `node:22-alpine`. The Containerfile
now pins `npm@12.2.3`, which removes the finding.

## Practical commands

```bash
./scripts/security-scan.sh secrets
./scripts/security-scan.sh secrets /path/to/other/source
./scripts/security-scan.sh image localhost/forgeops-task-api:0.1.0
./scripts/security-scan.sh all
```

## Testing performed

- Clean repository: Gitleaks exit 0, `no leaks found`
- Planted a canary (`TEST_SECRET_` followed by six digits) in a scratch
  directory: Gitleaks exit 1 with `leaks found: 1` — proving the gate blocks
- Original app image: Trivy exit 1 with CRITICAL CVE-2026-137199
- Rebuilt image with pinned npm: Trivy exit 0, no CRITICAL findings
- Reports written to `security/reports/`, tar artifacts removed afterward

## Troubleshooting

| Symptom | Likely cause | Diagnosis |
|---|---|---|
| Gitleaks reports nothing for a known token | Default rules do not cover the format | Add a rule to `security/gitleaks.toml` |
| `Failed to load config` | Empty `[allowlist]` block | Remove it or give it a path/regex |
| Trivy exit 1 after image rebuild | Vulnerable OS/npm layer remains | Inspect `trivy-report.json`, update base or package |
| Trivy cannot read image | Tar export failed | Check `podman save` output and disk space |

## Interview preparation

**Beginner:** Why scan images instead of only source code?  
**Answer:** Images include OS packages and transitive dependencies that are
not visible in application source.

**Intermediate:** What is a canary token in a security gate?  
**Answer:** A harmless fake secret deliberately planted to prove the scanner
actually blocks a leak.

**Advanced:** Why block only CRITICAL findings in a lab?  
**Answer:** It keeps the feedback loop fast and focused while still enforcing
a hard gate. Thresholds should be tightened as the team's remediation capacity
grows.

**Scenario:** A build is blocked by a CRITICAL CVE in a base image. What do you
do?  
**Answer:** Confirm the CVE in the report, check for a fixed upstream tag or
package version, rebuild, and re-scan. Do not disable the gate.
