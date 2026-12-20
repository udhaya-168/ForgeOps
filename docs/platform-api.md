# Platform API

Status: **Phase 03.1 guarded deploy/rollback actions applied** (2026-12-20).
Earlier sections below describe the original Milestone 2 build; the endpoint
matrix and verified behaviour are expanded in later phases. Current automated
checks: 134 platform API tests passed on SQLite plus 1 optional PostgreSQL
integration test (skipped unless `FORGEOPS_TEST_DATABASE_URL` is set).

## 1. Purpose

The developer portal needs one trustworthy view of a stack made of six
independent tools. The FastAPI service in `apps/platform-api/` is that single
entry point. It:

- authenticates local users and issues short-lived JWTs,
- enforces a three-level role hierarchy,
- probes Gitea, Jenkins, Prometheus, Loki, Alertmanager and rootless Podman,
- persists users and authentication/user-management audit events in
  PostgreSQL (or the SQLite fallback used for local development and tests),
- records authentication and user-management events in an audit trail,
- serves read-only local Podman image inventory and blue-green release/rollback
  history from `deployment/releases.log` and Nginx upstream configuration,
- exposes read-only security scan metadata, local backup run inventory, and
  non-secret runtime settings,
- executes guarded deploy/rollback actions when explicitly enabled, with RBAC,
  strict confirmation, a single-flight lock, and audit records.

The browser never receives Gitea or Jenkins credentials: only the API talks to
them, server-side.

## 2. Architecture

```mermaid
flowchart LR
    UI[React portal] -->|Bearer JWT| API[Platform API :8090]
    API --> GITEA[Gitea :3001]
    API --> JENKINS[Jenkins :8082]
    API --> PROM[Prometheus :9090]
    API --> LOKI[Loki :3100]
    API --> AM[Alertmanager :9093]
    API -->|unix socket| PODMAN[Rootless Podman]
    API --> DB[(PostgreSQL users + audit<br/>SQLite fallback)]
```

Each upstream is wrapped in an adapter with a uniform contract:

```text
check() -> ServiceHealth(name, status, latency_ms, version, detail)
```

`status` is `up`, `degraded` (4xx: reachable but not healthy/authorised) or
`down` (5xx, timeout, connection failure). Probes run concurrently with
`asyncio.gather`, so total latency is the slowest service, not the sum.
A broken upstream can never raise through the API and break the dashboard.

### Database foundation (Phase 01.2)

- `FORGEOPS_DATABASE_URL` selects PostgreSQL (`postgresql://...` or
  `postgres://...`). When it is empty, the API uses SQLite at
  `FORGEOPS_DATABASE_PATH` for lightweight local development and unit tests.
- Versioned SQL migrations live in `migrations/sqlite/` and
  `migrations/postgres/`. Applied versions are recorded in the
  `schema_migrations` table, so migrations are idempotent and safe to rerun.
- Migrations run automatically during application startup. Operators can also
  run them explicitly with `python -m app.migrate`.
- Repositories in `app/repositories.py` own user and audit SQL; routers and
  dependencies do not depend on a specific driver. `app/db.py` provides a small
  connection wrapper that translates `?` placeholders for PostgreSQL.
- `GET /readyz` checks database connectivity and returns `503` when the
  database is unavailable; `GET /healthz` remains a process liveness probe.

### Container runtime (Phase 01.3)

- `apps/platform-api/Containerfile` builds a non-root `python:3.12-slim` image
  running as UID 1000 (`forgeops`) with pinned production dependencies.
- `container-entrypoint.sh` waits for PostgreSQL, then starts `python -m app`;
  pending migrations still run during application lifespan startup.
- Compose service `platform-api` listens on `127.0.0.1:8090`, connects to the
  existing PostgreSQL service, and mounts the rootless Podman socket at
  `/run/podman/podman.sock`.
- `userns_mode: keep-id` maps the image UID 1000 to the host user so the
  non-root process can read the rootless Podman socket. No host UID other than
  the local runtime user is involved.
- Runtime secrets come from gitignored `containers/.env` (mode `600`); the
  container image excludes `.env` files via `.dockerignore`.

### Release and registry visibility (Phase 02.2)

- `GET /api/v1/registry/images` asks the Podman adapter for
  `/libpod/images/json` and `/libpod/containers/json?all=true`, then returns a
  sanitized inventory: short ID, tags, creation time, size, and container
  usage. Labels and image history are discarded; missing socket or Podman
  failures map to `502`.
- `GET /api/v1/releases` parses `deployment/releases.log` into newest-first
  deployment/rollback events and reads the `api_green` (serving) and
  `api_blue` (standby) ports from `containers/nginx/nginx.conf`. `limit`
  defaults to `100` (maximum `500`) while `total` reports all valid events.
- Malformed log lines and invalid timestamps are skipped. Missing files return
  an explicit unavailable/empty response (`log_available: false`) instead of
  failing the endpoint; unreadable paths return `503`.
- Both endpoints are read-only and require the `viewer` role. No deploy,
  rollback, or image-management action is exposed.

### Security, backup and runtime visibility (Phase 02.3)

- `GET /api/v1/security/status` parses `security/gitleaks.toml` for counts and
  the canary flag (never rule expressions), and returns metadata for
  `security/reports/gitleaks-report.json` and `trivy-report.json`: presence,
  clean/findings/invalid/missing status, counts, artifact name, mtime, and
  size. Report contents and findings are never returned. Malformed JSON is
  reported as `invalid`; unreadable files return `503`.
- `GET /api/v1/backup/runs` scans configured `backups/` for directories whose
  names match `YYYYMMDDTHHMMSS`. It returns newest-first metadata from
  `manifest.txt` and `SHA256SUMS`: status (`complete`/`partial`), quiesce flag,
  branch, 12-character commit prefix, file names/count/size. Symlinked
  directories, manifests, and files are ignored; manifest host/user values are
  never returned. `limit` defaults to `50` (range `1–200`). A missing root
  returns `available: false`; a non-directory or unreadable root returns `503`.
- `GET /api/v1/settings` returns non-secret runtime values only: app name,
  version, environment, database dialect, token TTL, request timeout, and an
  integration endpoint map. Integration URLs have userinfo, query strings, and
  fragments stripped before the response is built; tokens, passwords, JWT
  secrets, and database URLs are never included.
- All three endpoints are read-only and require the `viewer` role. No scan
  execution, backup restore, or settings mutation is exposed.

### Restic backup and recovery (M07)

- `GET /api/v1/backup/restic/status` (viewer+) reports whether restic, the
  repository and the password file are configured, plus recent snapshots. A
  missing tool is reported as an error string, never simulated.
- `GET /api/v1/backup/restic/snapshots` (viewer+) lists snapshots.
- `POST /api/v1/backup/restic/backup` and `/check` (developer+) run
  `restic backup` / `restic check` and record the outcome.
- `POST /api/v1/backup/restic/restore-plan` (developer+) runs a dry-run
  restore; `POST /api/v1/backup/restic/restore` (admin) requires
  `confirm: true` and a target inside `FORGEOPS_RESTIC_RESTORE_ROOT`.
- `GET /api/v1/backup/restic/runs` (viewer+) shows the operation history.
- The repository password is passed by file path only; commands use argv
  lists with `shell=False`; every attempt is recorded and sensitive actions
  are audited (`backup.restic.*`).
- Live backup/restore requires the restic binary, a repository and a password
  file; absent tools return explicit `503`/`409` errors.

### Supply-chain security and findings (M06)

- `GET /api/v1/security/tools` (viewer+) reports whether Syft, Cosign and a
  Cosign public key are available. Absent tools are reported, never simulated.
- `POST /api/v1/security/sbom` (developer+) runs `syft <image> -o spdx-json`,
  stores the document (2 MB limit) and returns artifact metadata. A missing
  tool returns 503; a failing tool returns a sanitized 502.
- `POST /api/v1/security/verify-signature` (developer+) runs
  `cosign verify --key <public key> <image>`; a configured key is required
  (409 otherwise).
- `GET /api/v1/security/artifacts` (viewer+) lists stored SBOM/signature records.
- `POST /api/v1/security/passports/{id}/evaluate` (developer+) applies the
  deterministic passport policy and creates idempotent findings for missing,
  failed or absent evidence.
- `GET /api/v1/security/findings` (viewer+) and
  `PATCH /api/v1/security/findings/{id}` (developer+) list and remediate or
  accept findings with an actor and note.
- Audit: `security.sbom`, `security.verify_signature`, `security.evaluate`,
  `security.finding.resolve`.
- Live SBOM and signature runs require the Syft/Cosign binaries. The
  integration is tested with controlled stub executables and reports missing
  tools honestly at runtime.

### Release evidence passports (M05)

- `GET /api/v1/releases/passports` (viewer+) lists passports with their
  evidence and a `missing` list; `GET .../{id}` returns one.
- `POST /api/v1/releases/passports` (developer+) creates a passport for a
  version with an optional project, commit, image and notes. Versions are
  unique (409 on duplicates).
- `PUT .../{id}/evidence/{kind}` (developer+) records or replaces one of the
  ten evidence kinds (`commit`, `build`, `tests`, `security_scan`, `sbom`,
  `image`, `signature`, `approval`, `deployment`, `health_verification`) with
  a status (`present`, `missing`, `failed`), reference and detail. Anything
  not `present` is reported as missing; nothing is inferred.
- `GET /api/v1/releases/passports/trace?image=...&commit_sha=...` (viewer+)
  returns matching passports plus deployment events from the release log for
  the same image.
- Audit actions: `release.passport.create`, `release.passport.evidence`.

### OCI registry (M04)

- The local distribution registry runs at `127.0.0.1:5000` with a persistent
  volume (`forgeops-registry-data`); it is loopback-only and unauthenticated by
  design on this single-user host.
- `GET /api/v1/registry/repositories` (viewer+) lists repositories.
- `GET /api/v1/registry/repositories/{repository}/tags` and
  `.../tags/{tag}` (viewer+) return tags and manifest metadata (digest, media
  type, size, layer count/bytes, created timestamp from the config blob).
- `POST /api/v1/registry/promotions` (developer+) copies a manifest to a target
  repository/tag server-side; an existing target is refused unless
  `overwrite=true`. Audited as `registry.promote`.
- `GET /api/v1/registry/cleanup-proposals` (viewer+) lists superseded tags that
  no local image references. It is proposal-only: deletion is not exposed.
- Client workflow: `podman tag <image> 127.0.0.1:5000/<repository>:<tag>` then
  `podman push --tls-verify=false 127.0.0.1:5000/<repository>:<tag>`.

### Self-service portal (M03)

- `GET /api/v1/self-service` (viewer+) returns the caller identity and role,
  capability flags, registered projects with configuration health, the
  environments in use, current blue-green routing plus the five latest release
  events, Jenkins job status (`available: false` when Jenkins is unreachable),
  the caller's deployment requests (all requests for administrators), and
  documentation links.
- `POST /api/v1/self-service/deployment-requests` (developer+) records a
  pending request for a project; unknown or archived projects are rejected.
- `PATCH /api/v1/self-service/deployment-requests/{id}` (admin) approves or
  rejects a pending request and records the deciding administrator.
- Approval records intent only: it never deploys. Execution stays with
  `POST /api/v1/releases/deploy` (guarded actions).
- Audit actions: `deployment.request`, `deployment.approved`,
  `deployment.rejected`.

### Project registry (M02)

- `GET /api/v1/projects` (viewer+) lists registered projects;
  `include_archived=true` includes archived ones.
- `POST /api/v1/projects` (developer+) registers a project. The slug is
  generated from the name when omitted and must be unique (409 otherwise).
- `GET /api/v1/projects/{id}` (viewer+) returns one project.
- `PATCH /api/v1/projects/{id}` (developer+) updates configuration fields or
  archives/restores the project.
- `GET /api/v1/projects/{id}/history` (viewer+) returns the audit events for
  that project.
- `health` reports configuration state only (`configured`, `unconfigured`,
  `archived`); it never implies unmeasured runtime health.
- Mutations are audited as `project.create`, `project.update`,
  `project.archive` and `project.restore`.

### AI provider settings (M01)

- External model APIs only: no local model server, Ollama or GPU inference is
  installed or required. Supported providers: OpenAI, OpenAI-compatible,
  Anthropic and Google Gemini.
- `GET /api/v1/settings/ai` (admin) returns the saved provider configuration
  with `api_key_set` and a masked `api_key_masked` hint (`••••` plus the last
  four characters). The full key is never returned.
- `PUT /api/v1/settings/ai` (admin) saves provider, endpoint, model, timeout and
  enablement. `api_key` is optional: omitted keeps the stored key, an empty
  string removes it, any other value replaces it. Enabling requires a stored
  key. Endpoints must be http(s) URLs without embedded credentials.
- `POST /api/v1/settings/ai/test` (admin) sends one short prompt through the
  stored configuration and returns model, latency, reply excerpt and token
  usage, or a sanitized `502` error (401/403/429/timeout/connection failures).
  Each attempt is written to `ai_request_log` and the audit trail
  (`ai.config.update`, `ai.test`).
- `GET /api/v1/settings/ai/history` (admin) lists recent AI attempts with
  provider, model, purpose, outcome, latency and token counts. Prompt content
  and API keys are never stored.
- Keys are encrypted with Fernet before storage (`app/secrets.py`), using a key
  derived with SHA-256 from `FORGEOPS_AI_ENCRYPTION_SECRET` when set, otherwise
  from the mandatory `FORGEOPS_JWT_SECRET`. Rotating the source secret requires
  re-entering stored keys.

### Intelligence: resource readiness (M09 slice)

- `GET /api/v1/intelligence/resources` (viewer+) returns a deterministic
  `ok`/`warning`/`blocked` assessment with the measured load, memory, disk and
  CPU count. Blocking thresholds: memory or disk >= 90%, load >= 1.5x cores.
  The Self-Service Portal disables deployment requests while scheduling is
  blocked.

### Guarded release actions (Phase 03.1)

- `GET /api/v1/releases/actions` (viewer+) reports `enabled`, `busy`, the
  caller's `role`, script availability flags, and whether `can_deploy` /
  `can_rollback` are currently true. It never executes scripts.
- `POST /api/v1/releases/deploy` and `POST /api/v1/releases/rollback` require
  `developer` or `admin`. Both require a strict boolean `{"confirm": true}`;
  missing, false, or non-boolean confirmation returns `422`. Deploy accepts an
  optional `version` (1–64 characters matching `^[A-Za-z0-9][A-Za-z0-9._-]*$`;
  blank becomes automatic `ci-<timestamp>`).
- Actions are disabled by default (`FORGEOPS_ACTIONS_ENABLED=false`) and return
  `503` until enabled. The Compose runtime keeps them disabled because its
  repository mounts are read-only and the container has no host Podman CLI or
  scripts runtime. Enable on a host-run Platform API beside `scripts/` and
  rootless Podman, with the same environment needed by the scripts (for example
  `POSTGRES_PASSWORD`).
- Execution uses configured `FORGEOPS_DEPLOY_SCRIPT_PATH` /
  `FORGEOPS_ROLLBACK_SCRIPT_PATH` (never request input) as an argv list with
  `shell=False` and a timeout of `FORGEOPS_ACTION_TIMEOUT_SECONDS` (default
  `300`, range 1–3600). A single-flight lock rejects overlapping actions with
  `409`; unexpected runner exceptions become a safe failure result. Script
  stdout/stderr go to `/dev/null` and are never returned, audited, or logged.
  The child environment strips `FORGEOPS_*` variables so API JWT/admin secrets
  do not reach scripts, while keeping script inputs such as `POSTGRES_*`.
- Responses contain only `action`, `outcome` (`success`/`failure`), `exit_code`,
  `duration_ms`, `target`, and a fixed safe `detail` such as `Deploy script
  completed` or `Deploy script timed out after 300 seconds`. Each executed
  attempt writes audit action `release.deploy` (target `version` or `auto`) or
  `release.rollback` (target `standby`) with actor, outcome, safe detail, and
  client address.
- The portal shows deploy/rollback buttons only when `/releases/actions`
  permits them, requires checkbox confirmation in a modal (plus client-side
  version validation for deploy), displays success/failure/API error notices,
  and reloads release history afterward. `/releases` remains read-only.

## 3. Authentication and RBAC

| Role | Rank | Can do |
|---|---|---|
| `viewer` | 1 | Read health, current user, and read-only views |
| `developer` | 2 | Viewer actions plus guarded deploy/rollback actions when enabled |
| `admin` | 3 | Everything, including users, audit, and guarded deploy/rollback |

- Passwords are hashed with **PBKDF2-HMAC-SHA256**, a random 16-byte salt and
  600,000 iterations. The iteration count is stored in the hash so it can be
  raised later without invalidating existing users.
- Login returns an **HS256 JWT** with `sub`, `role`, `iat`, `exp`, `iss` and
  `aud`. The API validates issuer, audience, expiry and signature.
- **Login throttling** blocks a username + address pair after five failures in
  five minutes and returns `429` with `Retry-After`.
- Unknown usernames are checked against a dummy hash so response timing does
  not reveal whether an account exists.
- Every login attempt is written to `audit_events` with actor, outcome and
  client address. Passwords and tokens are never logged.

Tokens are stateless: logout is a client-side token discard and the portal
clears the token on sign-out or any API `401`. Revocation would need a token
version or denylist, so a copied token remains valid until expiry.
`get_current_user` reloads the user row on every request, so deactivation and
role changes take effect immediately on the next request; password reset does
not invalidate an already-issued token.

### User management and audit center (Phase 02.1)

- `GET /api/v1/users` lists local accounts for administrators.
- `POST /api/v1/users` creates an account with role `admin`, `developer`, or
  `viewer`. Usernames are trimmed, 3–64 characters using letters, digits,
  `.`, `_`, or `-`, and unique case-insensitively. Passwords are 12–256
  characters. Duplicate usernames return `409`.
- `PATCH /api/v1/users/{id}` updates any combination of `role`, `is_active`,
  and `password`. Empty updates and invalid values return `422`; unknown IDs
  return `404`.
- Safeguards reject attempts to demote or deactivate the last active
  administrator or to demote/deactivate the caller's own account with `400`.
- Audit actions `user.create` and `user.update` record actor, target, outcome,
  client address, and a safe change summary (`role=...`, `active=...`,
  `password reset`). Passwords and password hashes are never returned, logged,
  or written to audit details.

## 4. Endpoints

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/healthz` | public | Liveness probe |
| GET | `/readyz` | public | Readiness probe (database ping) |
| GET | `/` | public | Service metadata |
| POST | `/api/v1/auth/login` | public | Password login |
| GET | `/api/v1/auth/me` | viewer+ | Current user |
| GET | `/api/v1/health` | viewer+ | All six probes at once |
| GET | `/api/v1/health/{service}` | viewer+ | One probe |
| GET | `/api/v1/registry/images` | viewer+ | Local Podman image inventory |
| GET | `/api/v1/releases` | viewer+ | Release/rollback history and current routing (`limit`) |
| GET | `/api/v1/releases/actions` | viewer+ | Guarded action availability for the current caller |
| POST | `/api/v1/releases/deploy` | developer+ | Guarded blue-green deploy (strict confirmation, optional `version`) |
| POST | `/api/v1/releases/rollback` | developer+ | Guarded rollback (strict confirmation) |
| GET | `/api/v1/security/status` | viewer+ | Gitleaks config counts and report metadata |
| GET | `/api/v1/backup/runs` | viewer+ | Local backup inventory (`limit`) |
| GET | `/api/v1/settings` | viewer+ | Non-secret runtime configuration |
| GET | `/api/v1/backup/restic/status` | viewer+ | Restic configuration and snapshots |
| GET | `/api/v1/backup/restic/snapshots` | viewer+ | Restic snapshots |
| POST | `/api/v1/backup/restic/backup` | developer+ | Run a Restic backup |
| POST | `/api/v1/backup/restic/check` | developer+ | Check repository integrity |
| POST | `/api/v1/backup/restic/restore-plan` | developer+ | Dry-run restore |
| POST | `/api/v1/backup/restic/restore` | admin | Confirmed restore into the restore root |
| GET | `/api/v1/backup/restic/runs` | viewer+ | Restic operation history |
| GET | `/api/v1/security/tools` | viewer+ | Supply-chain tool availability |
| POST | `/api/v1/security/sbom` | developer+ | Generate and store an SBOM |
| POST | `/api/v1/security/verify-signature` | developer+ | Verify an image signature |
| GET | `/api/v1/security/artifacts` | viewer+ | Stored SBOM/signature records |
| POST | `/api/v1/security/passports/{id}/evaluate` | developer+ | Evaluate passport policy into findings |
| GET | `/api/v1/security/findings` | viewer+ | Security findings |
| PATCH | `/api/v1/security/findings/{id}` | developer+ | Remediate or accept a finding |
| GET | `/api/v1/releases/passports` | viewer+ | Release evidence passports |
| POST | `/api/v1/releases/passports` | developer+ | Create a passport |
| GET | `/api/v1/releases/passports/{id}` | viewer+ | Passport with evidence and missing list |
| PUT | `/api/v1/releases/passports/{id}/evidence/{kind}` | developer+ | Record or replace evidence |
| GET | `/api/v1/releases/passports/trace` | viewer+ | Passports and deployments by image/commit |
| GET | `/api/v1/registry/repositories` | viewer+ | Registry repositories |
| GET | `/api/v1/registry/repositories/{repo}/tags` | viewer+ | Tags for a repository |
| GET | `/api/v1/registry/repositories/{repo}/tags/{tag}` | viewer+ | Manifest metadata |
| POST | `/api/v1/registry/promotions` | developer+ | Promote a manifest to another repository/tag |
| GET | `/api/v1/registry/cleanup-proposals` | viewer+ | Proposal-only cleanup list |
| GET | `/api/v1/self-service` | viewer+ | Portal summary for the caller |
| GET | `/api/v1/self-service/deployment-requests` | viewer+ | Caller-scoped request list |
| POST | `/api/v1/self-service/deployment-requests` | developer+ | Record a deployment request |
| PATCH | `/api/v1/self-service/deployment-requests/{id}` | admin | Approve or reject a pending request |
| GET | `/api/v1/projects` | viewer+ | Registered projects (`include_archived`) |
| POST | `/api/v1/projects` | developer+ | Register a project |
| GET | `/api/v1/projects/{id}` | viewer+ | One project |
| PATCH | `/api/v1/projects/{id}` | developer+ | Update or archive/restore a project |
| GET | `/api/v1/projects/{id}/history` | viewer+ | Project audit history |
| GET | `/api/v1/settings/ai` | admin | AI provider configuration (key masked) |
| GET | `/api/v1/settings/ai/history` | admin | Recent AI request/usage records |
| PUT | `/api/v1/settings/ai` | admin | Save AI provider configuration |
| POST | `/api/v1/settings/ai/test` | admin | Test the stored AI provider connection |
| GET | `/api/v1/users` | admin | Local user list |
| POST | `/api/v1/users` | admin | Create local user |
| PATCH | `/api/v1/users/{id}` | admin | Update role, active status, or password |
| GET | `/api/v1/audit` | admin | Audit trail (`limit`, `action`) |
| GET | `/docs` | public | OpenAPI UI (loopback only) |

Interactive docs: <http://127.0.0.1:8090/docs>.

## 5. Files

| Path | Responsibility |
|---|---|
| `app/main.py` | App factory, lifespan, migrations, CORS, request ID and security headers |
| `app/config.py` | `FORGEOPS_*` settings, JWT secret and database URL validation |
| `app/security.py` | PBKDF2 hashing, JWT encode/decode, login throttle |
| `app/db.py` | Database abstraction (PostgreSQL/SQLite) and migration runner |
| `app/repositories.py` | User and audit repositories (SQL and transactions) |
| `app/actions.py` | Guarded deploy/rollback runner, safe script execution, and single-flight lock |
| `app/migrate.py` | Explicit migration CLI (`python -m app.migrate`) |
| `migrations/` | Versioned dialect-specific SQL migrations |
| `Containerfile` | Non-root runtime image (Python 3.12 + pinned dependencies) |
| `container-entrypoint.sh` | Waits for PostgreSQL, then starts the API |
| `.dockerignore` | Excludes env files, virtualenv, tests and local data from the image |
| `app/deps.py` | Request settings, DB connection, bearer auth, role checks |
| `app/models.py` | Pydantic request/response models |
| `app/adapters/` | One adapter per upstream plus the base class |
| `app/routers/` | Auth, health, users, audit, registry, releases, release actions, security, backup, settings, and upstream read routers |
| `tests/` | 134 SQLite tests plus 1 optional PostgreSQL integration test |

## 6. Configuration

Copy `apps/platform-api/.env.example` to `.env` (git-ignored), restrict it with
`chmod 600 .env`, and set:

```dotenv
FORGEOPS_ADMIN_PASSWORD=<at least 12 random characters>
FORGEOPS_JWT_SECRET=<openssl rand -hex 32>
```

Everything else has a loopback-friendly default. Notable variables:

| Variable | Default | Notes |
|---|---|---|
| `FORGEOPS_DATABASE_URL` | empty | PostgreSQL URL (`postgresql://...`); takes precedence over SQLite |
| `FORGEOPS_DATABASE_PATH` | `data/platform.db` | SQLite file when `FORGEOPS_DATABASE_URL` is empty; ignored by Git |
| `FORGEOPS_DATABASE_CONNECT_TIMEOUT_SECONDS` | `5` | PostgreSQL connection timeout in seconds |
| `FORGEOPS_TOKEN_TTL_MINUTES` | `480` | 8-hour sessions |
| `FORGEOPS_ADMIN_USERNAME` | `admin` | Seeded only if password is set |
| `FORGEOPS_GITEA_TOKEN` | empty | Optional; version endpoint is public |
| `FORGEOPS_JENKINS_USER/TOKEN` | empty | Optional basic auth |
| `FORGEOPS_PODMAN_SOCKET` | `/run/user/<uid>/podman/podman.sock` | Rootless socket |
| `FORGEOPS_RELEASE_LOG_PATH` | `deployment/releases.log` | Read-only release log; in Compose `/app/deployment/releases.log` |
| `FORGEOPS_NGINX_CONFIG_PATH` | `containers/nginx/nginx.conf` | Read-only Nginx config for `api_green`/`api_blue` ports; in Compose `/app/containers/nginx/nginx.conf` |
| `FORGEOPS_SECURITY_DIR` | `security` | Read-only scan config/reports directory; in Compose `/app/security` |
| `FORGEOPS_BACKUP_ROOT` | `backups` | Read-only backup inventory root; in Compose `/app/backups` |
| `FORGEOPS_ACTIONS_ENABLED` | `false` | Enables guarded deploy/rollback endpoints; keep `false` in Compose |
| `FORGEOPS_DEPLOY_SCRIPT_PATH` | `scripts/deploy.sh` | Host-side deploy script executed without a shell |
| `FORGEOPS_ROLLBACK_SCRIPT_PATH` | `scripts/rollback.sh` | Host-side rollback script executed without a shell |
| `FORGEOPS_ACTION_WORKDIR` | repository root | Working directory for script execution |
| `FORGEOPS_ACTION_TIMEOUT_SECONDS` | `300` | Script timeout in seconds (`1–3600`) |

`FORGEOPS_DATABASE_URL` may embed a password. Keep it in a git-ignored `.env`
(mode `600`) or environment variable; the API logs only the database dialect,
not the URL.

`FORGEOPS_JWT_SECRET` is required in every environment: it must contain at
least 32 random characters. Missing, short, or placeholder values stop startup
with an error. If `FORGEOPS_ADMIN_PASSWORD` is set it must be at least 12
characters and not a known default; there is no built-in password.

## 7. Run and test

```bash
# From apps/platform-api
cd apps/platform-api
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env            # set the secrets above, then: chmod 600 .env

.venv/bin/python -m app.migrate # optional: startup also applies migrations
.venv/bin/pytest                # 134 passed; PostgreSQL integration test skipped by default
```

Start and inspect the local API from the repository root:

```bash
./scripts/platform-api.sh start
./scripts/platform-api.sh status
./scripts/platform-api.sh logs
./scripts/platform-api.sh stop
```

Container runtime (through the portal Nginx on `127.0.0.1:8080`):

```bash
cp containers/.env.example containers/.env  # fill secrets, then chmod 600
./scripts/deploy-podman.sh
curl -fsS http://127.0.0.1:8080/healthz
curl -fsS http://127.0.0.1:8080/readyz
```

The platform API container requires `FORGEOPS_JWT_SECRET`,
`FORGEOPS_ADMIN_PASSWORD`, and `POSTGRES_PASSWORD` in `containers/.env`. It
connects to PostgreSQL over loopback using the same database credentials as the
Task API; `containers/.env` is gitignored and must remain mode `600`.

Run the optional PostgreSQL integration test against a disposable database
whose name contains `test` (the test truncates its tables):

```bash
FORGEOPS_TEST_DATABASE_URL="postgresql://forgeops:${POSTGRES_PASSWORD}@127.0.0.1:5432/forgeops_test" \
  .venv/bin/pytest tests/test_postgres_integration.py
```

Manual check (with `FORGEOPS_ADMIN_PASSWORD` exported from your local `.env`):

```bash
TOKEN=$(curl -s -X POST http://127.0.0.1:8090/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d "{\"username\":\"admin\",\"password\":\"${FORGEOPS_ADMIN_PASSWORD}\"}" |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

curl -s http://127.0.0.1:8090/api/v1/health \
  -H "Authorization: Bearer $TOKEN" | python3 -m json.tool
```

## 8. Verified behaviour

### Phase 03.1 verification (2026-12-20)

| Check | Result |
|---|---|
| Platform API tests | 134 passed, 1 optional PostgreSQL integration test skipped |
| Web tests and build | 54 passed across 16 test files; `tsc --noEmit && vite build` passed |
| Action status | `GET /api/v1/releases/actions` requires auth (`401`), reports role/script/availability flags without executing scripts; disabled by default and in Compose |
| Deploy/rollback guards | Viewer gets `403`; missing/false/non-boolean `confirm` and invalid deploy versions get `422`; disabled runtime gets `503`; lock contention gets `409`; runners are not called on rejected guards |
| Execution and audit | Developer success/failure returns safe `outcome`, `exit_code`, `duration_ms`, `target`, and fixed `detail`; audit records `release.deploy` / `release.rollback` with actor, target, outcome, detail, and client IP; runner exceptions become generic failures without leaking exception text |
| Script runner | Tests with executable stub scripts verify version argument delivery, exit-code handling, missing/non-executable scripts, timeout, and that raw stdout/stderr markers never appear in results |
| Portal | `/deployments` and `/rollback` show controls only for permitted developer/admin callers with enabled actions and available scripts; confirmation checkbox required; invalid deploy version blocks submission; success/failure/API errors render and history reloads; viewer/disabled statuses show explanatory notices |
| Container config | `podman-compose config` validated with `FORGEOPS_ACTIONS_ENABLED=false`; portal `nginx -t` passed with the 330s `/api/` proxy timeout |
| Secret scan | Gitleaks repository scan reported no leaks |
| Live actions | Not executed against the stopped stack; script execution was verified with stub scripts and a fake runner |

### Phase 02.3 verification (2026-12-20)

| Check | Result |
|---|---|
| Platform API tests | 113 passed, 1 optional PostgreSQL integration test skipped |
| Web tests and build | 46 passed across 16 test files; `tsc --noEmit && vite build` passed |
| Security metadata | Real `security/gitleaks.toml` parsed as 1 custom rule, 1 allowlist, canary enabled; real reports return `clean` with 0 findings and 0 vulnerabilities; viewer `200`, unauthenticated `401`, missing files `incomplete`, malformed report `invalid`, unreadable file `503`, report contents absent from response |
| Backup inventory | Real `backups/20261219T215424` returned as `complete`, quiesced, 7 files/573399 bytes, branch `main`, commit `8dcbde9271cd`; tests cover newest-first sorting, `limit` validation, partial runs, symlink exclusion, missing root unavailable state, non-directory root `503` |
| Runtime settings | Viewer receives app/version/environment/dialect/TTL/timeout and sanitized integration endpoints; URL userinfo/query/fragment stripped; secret keys and values absent; unauthenticated `401` |
| Portal | `/security`, `/backup`, `/settings` wired to live APIs with loading/empty/error states and a scoped Settings theme selector; no scan/restore/settings mutations |
| Container config | `podman-compose config` validated with read-only deployment, nginx, security, and backups directory mounts |
| Secret scan | Gitleaks repository scan reported no leaks |

### Phase 02.2 verification (2026-12-20)

| Check | Result |
|---|---|
| Platform API tests | 95 passed, 1 optional PostgreSQL integration test skipped |
| Web tests and build | 36 passed; `tsc --noEmit && vite build` passed |
| Registry inventory | Local images returned with sanitized fields and container usage; labels/history excluded; viewer allowed, unauthenticated `401`, Podman failure `502` |
| Release history | 3 valid fixture events returned newest-first; 4 malformed lines skipped; `limit` applied while `total` preserved; invalid limits `422` |
| Current routing | `api_green` 3000 serving / `api_blue` 3010 standby parsed from Nginx config; missing files return `available: false`, `log_available: false`, empty events; unreadable file `503` |
| Portal | `/registry`, `/deployments`, `/releases`, `/rollback` wired to live APIs with loading/empty/error states and no execute controls |
| Container config | `podman-compose config` validated with read-only deployment and nginx directory mounts |
| Secret scan | Gitleaks repository scan reported no leaks |

### Phase 02.1 verification (2026-12-20)

| Check | Result |
|---|---|
| Platform API tests | 83 passed, 1 optional PostgreSQL integration test skipped |
| Web tests and build | 29 passed; `tsc --noEmit && vite build` passed |
| User creation | `201`; duplicate case-insensitive username `409`; validation `422`; no password/hash in response or audit |
| User updates | Role, active status, and password reset `200`; unknown ID `404`; empty/invalid payload `422` |
| RBAC | Viewer and developer receive `403` on create/update |
| Lockout safeguards | Last active admin and self-demotion/deactivation rejected with `400`; other admin deactivation allowed |
| Audit trail | `user.create` / `user.update` success and failure events; password reset audited as `password reset` only |
| Portal | `/users` and `/audit` wired to live API with loading/empty/error states and mutation feedback |
| Secret scan | Gitleaks repository scan reported no leaks; local gitignored `.env` files excluded |

### Phase 01.3 runtime verification (2026-12-20)

| Check | Result |
|---|---|
| Platform API and web test suites | 70 passed / 1 skipped and 20 web tests passed |
| Container images | `forgeops-platform-api:0.1.0` and `forgeops-portal:0.1.0` built |
| Compose core stack | PostgreSQL, Task API, Platform API, and portal healthy |
| Portal through Nginx | `/` and `/login` returned SPA HTML with security headers |
| Platform API through Nginx | `/healthz` and `/readyz` returned 200 with `database: postgres` |
| Auth/RBAC smoke test | Admin login, `/auth/me`, `/summary`, `/health/podman`, `/containers`, `/users`, and `/audit` returned 200 |
| Podman socket | Non-root container UID 1000 read `/run/podman/podman.sock`; Podman 3.4.4 probe `up` |
| Task API compatibility | `/health`, `/ready`, `/version`, `/metrics`, and Task CRUD through Nginx passed |
| PostgreSQL migrations | `001_initial_schema` recorded; `users`, `audit_events`, and existing `tasks` table present |
| Cleanup | Core containers stopped; ports 5432/3000/8090/8080 closed |

### Phase 01.2 verification (2026-12-20)

| Check | Result |
|---|---|
| SQLite test suite | 70 passed, 1 skipped (optional PostgreSQL integration) |
| PostgreSQL 16-alpine integration (temporary container) | Passed: migrations, idempotent rerun, `/readyz`, admin/viewer login, users, audit |
| Legacy SQLite schema upgrade | Existing user row preserved; `001_initial_schema` recorded |
| Migration parity check | SQLite and PostgreSQL migration versions match |
| Startup with invalid database URL | Rejected before serving requests |

### Original Milestone 2 verification (2026-12-19)

| Check | Result |
|---|---|
| Unit/integration tests | 27 passed |
| Unauthenticated `/api/v1/health` | `401` |
| Wrong password | `401`, generic message, audited |
| Live aggregate health | `up` for all six services |
| Versions observed | Gitea 1.22.6, Jenkins 2.541.3, Prometheus 3.8.1, Loki 3.6.23, Alertmanager 0.35.1, Podman 3.4.4 |
| Podman probe | rootless unix socket, ~0.9 s |
| Resident memory | ~56 MB |
| Security headers | `nosniff`, `DENY`, `no-referrer`, `no-store`, `X-Request-ID` |

## 9. Troubleshooting

| Symptom | Diagnosis |
|---|---|
| `401` on every request | Missing/expired token, or secret changed after restart |
| `429` on login | Throttle active; wait `Retry-After` or restart the API |
| Service `down` with `connection failed` | Upstream not running or wrong port |
| Podman `down` with `socket not found` | Rootless socket path/UID mismatch |
| `degraded` with `HTTP 403` | Credentials missing for that upstream |
| `no such table: users` | Migrations did not run or `data/` not writable |
| API refuses to start at boot | `FORGEOPS_JWT_SECRET` missing/weak, admin password is a known default, or `FORGEOPS_DATABASE_URL` has an unsupported scheme |
| `psycopg` import error | Install API dependencies: `.venv/bin/pip install -r requirements-dev.txt` |
| `/readyz` returns `503` | PostgreSQL is stopped/unreachable or credentials in `FORGEOPS_DATABASE_URL` are wrong; check container and connection URL |
| Migration fails midway | Fix the error and rerun; applied versions are recorded in `schema_migrations` and migration files are idempotent |
| Tokens invalid after restart | `FORGEOPS_JWT_SECRET` changed or rotated |
| `409 Username already exists` | Usernames are unique case-insensitively; choose another name |
| `400 ... active administrator` / `... own role` | Lockout safeguard blocked demoting/deactivating the last admin or your own account |
| `422` on user create/update | Check username format (3–64), password length (12–256), role value, and that the PATCH body is not empty |
| `/api/v1/registry/images` returns `502` | Rootless Podman socket missing/inaccessible; check `FORGEOPS_PODMAN_SOCKET` and container UID mapping |
| Release pages show `unavailable` or empty history | `FORGEOPS_RELEASE_LOG_PATH` or `FORGEOPS_NGINX_CONFIG_PATH` missing/not mounted; check Compose read-only mounts and log line format |
| `503` from `/api/v1/releases` | Configured release path exists but cannot be read (permissions or directory instead of file) |
| `/api/v1/security/status` returns `incomplete` | Gitleaks config or report files missing/corrupt; run `./scripts/security-scan.sh` and check `security/reports/` |
| `/api/v1/security/status` returns `503` | Configured `FORGEOPS_SECURITY_DIR` file exists but cannot be read (permissions or directory instead of file) |
| Backup page says `Backup directory unavailable` | `FORGEOPS_BACKUP_ROOT` (or Compose `/app/backups`) missing or not mounted read-only |
| Backup page shows no runs | No `YYYYMMDDTHHMMSS` directories under the backup root, or manifests are unreadable; check `scripts/backup.sh` output |
| `503` from `/api/v1/backup/runs` | Configured backup root is not a directory or cannot be read |
| Integration URL missing query/userinfo | Expected: `/api/v1/settings` intentionally strips URL userinfo, query strings, and fragments so credentials never reach the browser |
| `503` from deploy/rollback with `Guarded release actions are disabled` | `FORGEOPS_ACTIONS_ENABLED` is false (default and Compose). Enable it only on a host-run Platform API that can execute `scripts/` and reach rootless Podman |
| `403` on deploy/rollback | Caller is a `viewer`; developer or admin role is required |
| `409` on deploy/rollback | Another release action holds the single-flight lock; wait for it to finish and check `deployment/releases.log` |
| `422` on deploy/rollback | Send strict JSON boolean `{"confirm": true}`; deploy `version` must be 1–64 letters/digits/`.`/`_`/`-` starting alphanumeric |
| Deploy/rollback returns `failure` with exit code or timeout | Inspect `deployment/releases.log` and API logs; raw script output is intentionally not returned. Ensure `POSTGRES_PASSWORD` and other script inputs are set in the API process environment |
| Deploy/Rollback buttons missing | `/api/v1/releases/actions` reports disabled runtime, viewer role, running action, or missing/non-executable script; check the notice text and permissions on `scripts/*.sh` |

Logs: `/tmp/opencode/forgeops-platform-api.log`.

## 10. Interview preparation

**Beginner — Why not let the browser call Gitea and Jenkins directly?**
It would require shipping service tokens to the browser, exposing them to any
user with dev tools. A backend-for-frontend keeps credentials server-side and
normalises six different APIs into one contract.

**Intermediate — Why JWT instead of server sessions?**
JWTs let the SPA call the API without a shared session store and are easy to
verify statelessly. The trade-off is revocation: a stolen token stays valid
until expiry unless a denylist or token version is added. Here TTL is 8 hours
and the API is loopback-only.

**Intermediate — Why PBKDF2 and not plain SHA-256?**
PBKDF2 is deliberately slow and salted, so offline guessing is expensive.
Argon2id is the modern first choice; PBKDF2 is used here because it is in the
Python standard library, keeping the dependency surface small. The stored
iteration count allows migration.

**Intermediate — Why versioned migrations instead of `CREATE TABLE IF NOT EXISTS` at startup?**
Migrations make schema changes explicit, ordered and auditable. The
`schema_migrations` table records which versions ran, so deployments can be
repeated safely and new columns or indexes reach existing databases without
manual SQL. `IF NOT EXISTS` is still used inside migration `001` to make the
baseline safe on databases created before migrations were introduced.

**Advanced — What does `degraded` vs `down` mean?**
`degraded` means the service answered but is not usable (4xx: unauthorised or
misconfigured). `down` means no usable answer (5xx, timeout, connection
failure). The dashboard can distinguish "fix credentials" from "start the
service".

**Scenario — One upstream hangs. What happens?**
Each probe has a 3-second timeout and runs concurrently, so the aggregate
returns within roughly the slowest probe. The hung service reports `down`;
the other five still report their real state.

**Beginner — Why block an administrator from deactivating themselves?**
It prevents accidental lockout. The last active-admin safeguard additionally
guarantees the system always has someone who can manage users.

**Intermediate — How do you audit a password reset without leaking the password?**
Record only the actor, target, action, outcome, and a constant summary such as
`password reset`. Never put request bodies, passwords, or hashes into logs or
audit rows.

**Advanced — Why check active status and role in the database on every request?**
JWTs are self-contained and could otherwise keep stale privileges after an
admin demotes or deactivates a user. Reloading the account makes those changes
effective immediately. Stateless JWTs still remain valid after a password
reset until expiry, which is why token versioning or a denylist is a later
hardening step.

**Beginner — Why show local Podman images instead of a remote registry?**
This stack stores images locally and does not contact an external registry.
Showing the rootless engine's actual image inventory is truthful and useful for
reviewing what containers are running, with no fabricated registry data.

**Intermediate — Why skip malformed release-log lines instead of failing?**
Operational logs are append-only and can be truncated or hand-edited. One bad
line should not hide valid deployment history, so parsing validates timestamp
and shape per line, skips bad entries, and returns only sanitized fields.

**Advanced — Why read the serving port from Nginx configuration instead of the last log line?**
The Nginx upstream block is the source of truth for live traffic. The log may
be stale or missing, a failed deploy leaves routing unchanged, or someone may
have edited the configuration directly. Reading both lets the UI show history
next to the actual current `api_green`/`api_blue` ports.

**Scenario — `deployment/releases.log` is rotated away. What happens?**
`GET /api/v1/releases` still returns `200` with `log_available: false`,
`total: 0`, and `events: []`, while `current` is still populated from
`containers/nginx/nginx.conf`. The portal shows an honest empty history instead
of a 500 error.

**Beginner — Why return only counts from security reports instead of the raw JSON?**
Trivy and Gitleaks reports can include file paths, rule matches, and snippets
that may contain sensitive data. The portal only needs gate status and counts,
so the API parses the reports server-side and returns safe metadata.

**Intermediate — Why ignore symlinked backup manifests and files?**
The backup root is operator-controlled, but a symlink could point outside it
and leak file metadata from elsewhere on the host. Skipping symlinks keeps the
inventory confined to regular files inside the timestamped run directory.

**Advanced — Why strip URL userinfo, query strings, and fragments in `/api/v1/settings`?**
Operators sometimes embed credentials or tokens in upstream URLs
(`https://user:pass@host/...` or `?token=...`). Even though these are config
values, returning them to a browser would expose secrets. Reducing URLs to
scheme, host/port, and path keeps the Settings view useful without leaking
credentials.

**Scenario — A backup run fails midway. How does the portal represent it?**
The directory still matches the run-ID pattern but is missing `manifest.txt`
or `SHA256SUMS`; `GET /api/v1/backup/runs` marks it `partial` so the operator
can see it needs inspection rather than assuming it is restorable. The portal
never executes restore actions.

**Beginner — Why require both RBAC and explicit confirmation for deploy/rollback?**
RBAC answers "may this user act at all"; confirmation answers "did they intend
this specific action right now." A developer with a stale tab or a script that
posts blindly should not promote an image accidentally. The API requires a
strict boolean `true`, and the portal adds a checkbox before enabling the final
button.

**Intermediate — Why invoke scripts as an argv list instead of a shell string?**
The deploy version becomes part of a command. Building a shell string would
invite command injection; passing `[script, version]` with `shell=False` makes
metacharacters literal. The version regex and length limit are defense in
depth, and script paths come from server settings rather than requests.

**Advanced — Why add a single-flight lock and a timeout?**
Two simultaneous deploys or a deploy racing a rollback would both edit
`containers/nginx/nginx.conf` and could leave routing inconsistent. A
non-blocking lock rejects the second action with `409`. The timeout stops a
hung build or health-check from holding the lock forever, records a failure,
and always releases the lock in `finally`.

**Scenario — A deploy script fails and prints an internal error. What does the API return?**
The runner sends script stdout/stderr to `/dev/null` and excludes
`FORGEOPS_*` API secrets from the child environment. The API returns a fixed
safe detail such as `Deploy script failed with exit code 1`; operators diagnose
from `deployment/releases.log` and service logs. This prevents accidental
credential or internal-path leakage to the browser.

**Intermediate — Why are guarded actions disabled in the Compose runtime?**
The Platform API container runs with read-only repository mounts and has no
host Podman CLI or scripts runtime. Keeping actions off enforces least
privilege by default. They can be enabled on a host-run API with access to
`scripts/` and rootless Podman, or behind a future dedicated runner component.

## 11. Next milestone

M7 portal polish and final hardening: responsive checks across both themes,
an approved live smoke test of guarded actions when the stack is next started,
and final documentation cleanup.

- `POST /api/v1/auth/logout` revokes the presented JWT (by `jti`) until its natural expiry; revoked tokens get `401`.

