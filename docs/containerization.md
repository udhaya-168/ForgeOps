# Phase 4 — Podman Containerization

This document explains how the ForgeOps stack runs as rootless Podman
containers on Ubuntu 22.04.

## Concept

A container image is a layered, immutable filesystem plus a startup command.
A container is a running instance of that image. Rootless Podman runs the
container process as an unprivileged host user, so container root maps to a
normal host UID.

## Architecture

```text
Browser/curl
  → nginx:alpine (127.0.0.1:8080)
  → forgeops-task-api (127.0.0.1:3000)
  → postgres:16-alpine (127.0.0.1:5432)
```

| File | Purpose |
|---|---|
| `app/Containerfile` | Non-root Node 22 image; installs prod deps only |
| `app/docker-entrypoint.sh` | Waits for DB, runs migration, starts API |
| `app/.dockerignore` | Keeps `node_modules`, `.env`, logs out of the image |
| `containers/compose.yml` | postgres + api + nginx stack |
| `containers/nginx/nginx.conf` | Reverse proxy on port 8080 |
| `scripts/deploy-podman.sh` | Build, start, verify, measure |

## Implementation details

The API image uses `USER node` (UID 1000). Migrations run at container startup
through `docker-entrypoint.sh`, which first waits for PostgreSQL using the
same `DATABASE_URL` the API uses. The migration is idempotent, so restarts are
safe.

### Environment limitation and workaround

Podman 3.4 on this host rejects compose-generated bridge networks because the
CNI `firewall` plugin does not support `cniVersion 1.0.0`. As a result,
container-name DNS is unavailable. The local stack therefore uses rootless
**host networking** with fixed localhost ports:

- Postgres: `127.0.0.1:5432`
- API: `127.0.0.1:3000`
- Nginx: `127.0.0.1:8080`

No system configuration was changed and no privileged ports are used. On a
host with compatible CNI plugins, `network_mode: host` can be replaced by a
dedicated internal network without changing application code.

## Phase 01.3 — Portal and platform API runtime

The core compose stack now includes the portal, platform API, Task API,
PostgreSQL, and Nginx:

```text
Browser/curl
  → forgeops-nginx (portal image, 127.0.0.1:8080)
      ├── /                         → built React SPA + history fallback
      ├── /api/, /healthz, /readyz  → forgeops-platform-api (127.0.0.1:8090)
      └── /tasks, /health, /ready, /version, /metrics
                                     → forgeops-api blue-green upstream
  → forgeops-postgres (127.0.0.1:5432)
```

| File | Purpose |
|---|---|
| `apps/platform-api/Containerfile` | Non-root Python 3.12 image for the platform API |
| `apps/platform-api/container-entrypoint.sh` | Waits for PostgreSQL, then starts the API |
| `apps/platform-api/.dockerignore` | Keeps env files, virtualenv, tests and data out of the image |
| `apps/web/Containerfile` | Multi-stage Node 22 build copied into `nginx:alpine` |
| `apps/web/.dockerignore` | Keeps `node_modules`, `dist`, logs and env files out of context |
| `containers/.env.example` | Required/optional runtime variables with empty placeholders |
| `containers/compose.yml` | postgres, api, platform-api and nginx(portal) services |

Runtime details:

- **Platform API:** listens on `127.0.0.1:8090`, uses the existing
  `forgeops` PostgreSQL database, applies migrations at startup, and binds the
  rootless Podman socket at `/run/podman/podman.sock`. Compose uses
  `userns_mode: keep-id` so image UID 1000 matches the host user who owns the
  socket. It also mounts `../deployment`, `./nginx`, `../security`, and
  `../backups` read-only at `/app/deployment`, `/app/containers/nginx`,
  `/app/security`, and `/app/backups` so the read-only release, registry
  visibility, security metadata, backup inventory, and settings pages can read
  their configured inputs without write access. Guarded deploy/rollback actions
  stay disabled in Compose (`FORGEOPS_ACTIONS_ENABLED=false`) because those
  scripts need host-side write access to the Nginx config and release log plus
  the Podman CLI. They can be enabled when the Platform API runs on the host
  beside `scripts/` and rootless Podman. Nginx's `/api/` proxy timeout is 330s
  to cover synchronous action execution.
- **Portal:** the production bundle is built inside the image; Nginx serves it
  from `/usr/share/nginx/html` with `try_files ... /index.html`. Existing Task
  API routes remain proxied to `api_green`/`api_blue`, so
  `scripts/deploy.sh` and `scripts/rollback.sh` keep working.
- **Secrets:** `containers/.env` is gitignored and mode `600`. It supplies
  `POSTGRES_PASSWORD`, `FORGEOPS_JWT_SECRET`, and `FORGEOPS_ADMIN_PASSWORD`
  (plus optional upstream tokens). No secrets are baked into images.

Configure and run:

```bash
cp containers/.env.example containers/.env
# Set POSTGRES_PASSWORD, FORGEOPS_JWT_SECRET, FORGEOPS_ADMIN_PASSWORD.
chmod 600 containers/.env
./scripts/deploy-podman.sh
```

`deploy-podman.sh` loads `containers/.env`, builds images, starts the stack,
waits for Task API and platform API health through Nginx, checks the portal
HTML, and prints resource usage.

If the PostgreSQL data volume already exists with an older password, rotate the
role password in place before recreating the containers:

```bash
podman start forgeops-postgres
# Run ALTER ROLE forgeops WITH PASSWORD '<new-value>'; inside the container.
podman exec -i forgeops-postgres psql -U forgeops -d forgeops
podman stop forgeops-postgres
```

Then update `containers/.env` (and `app/.env` for local development) and
recreate the stopped containers with `podman-compose up -d`; the named volume
and existing task rows are preserved.

### Phase 01.3 verification (2026-12-20)

| Check | Result |
|---|---|
| `nginx -t` in portal container | Syntax OK |
| Portal routes | `/` and `/login` served the SPA; `nosniff`, `DENY`, `no-referrer` headers present |
| Platform API probes | `/healthz` 200, `/readyz` 200 (`database: postgres`), migrations applied |
| Task API routes | `/health`, `/ready`, `/version`, `/metrics`, `/tasks` and CRUD passed through Nginx |
| Podman socket access | Container UID 1000 listed 14 ForgeOps containers; Podman probe `up` (3.4.4) |
| Resource snapshot | Core stack ~118 MB combined (API 23 MB, Nginx 13 MB, Platform API 56 MB, Postgres 26 MB) |
| Shutdown | Four core containers stopped cleanly; ports 5432/3000/8090/8080 closed |

### Phase 03.1 verification (2026-12-20)

- `podman-compose -f compose.yml config` validated; `FORGEOPS_ACTIONS_ENABLED`
  renders as `'false'`.
- `nginx -t` inside the existing portal image with the updated config reported
  syntax OK.
- No containers were left running; guarded deploy/rollback scripts were not
  executed live.

## Practical commands

```bash
cd containers
cp .env.example .env   # fill values, then chmod 600 .env
: "${POSTGRES_PASSWORD:?export POSTGRES_PASSWORD first}"
podman-compose -f compose.yml build
podman-compose -f compose.yml up -d
podman ps --format '{{.Names}} {{.Status}}'
curl -fsS http://127.0.0.1:8080/ | grep '<div id="root"></div>'
curl -fsS http://127.0.0.1:8080/health | python3 -m json.tool
curl -fsS http://127.0.0.1:8080/readyz
podman stats --no-stream
podman-compose -f compose.yml down
```

Use the same `POSTGRES_PASSWORD` value already stored in the Postgres data
volume, or the connection will fail with authentication errors. There is no
tracked default password.

Or use the helper:

```bash
./scripts/deploy-podman.sh
```

## Testing performed

- All three containers reported `healthy`
- `/health`, `/ready`, `/version` worked through Nginx
- Task create/list/delete worked through Nginx (`204` on delete)
- API process ran as `uid=1000(node)`
- Memory: API ~22 MB, Postgres ~23 MB, Nginx ~5 MB
- Stack stopped cleanly; no ports left listening

## Troubleshooting

| Symptom | Likely cause | Diagnosis |
|---|---|---|
| `host not found in upstream "api"` | Container DNS unavailable | Use host networking on this host; see above |
| API stuck at "waiting for database" | Wrong password or DB not listening | `podman logs forgeops-postgres`, check `DATABASE_URL` |
| Nginx `502` | API not ready yet | Check `podman logs forgeops-api`, wait for healthcheck |
| `/readyz` returns `503` | Platform API cannot reach PostgreSQL | Check `podman logs forgeops-platform-api` and `FORGEOPS_DATABASE_URL`/password |
| Platform API Podman probe `down` | Socket mount or UID mismatch | Verify `/run/user/1000/podman/podman.sock`, `userns_mode: keep-id`, and container UID 1000 |
| `password authentication failed` | Volume was initialized with an older password | Rotate the role with `ALTER ROLE` and update `containers/.env` and `app/.env` |
| `address already in use` | Another process or stale container owns a port | `ss -tulpen` and `podman ps -a`; recreate stopped ForgeOps containers |
| `HEALTHCHECK ... ignored` warning | Podman OCI image format | Compose-level healthchecks still apply |
| CNI firewall version warning | Podman 3.4 plugin mismatch | Harmless with host networking |
| Deploy/Rollback controls absent or API returns `503` | Guarded actions disabled (`FORGEOPS_ACTIONS_ENABLED=false`, default and Compose setting) or scripts missing/non-executable; run the Platform API on the host with actions enabled |

## Interview preparation

**Beginner:** Why use a multi-stage or layered build?  
**Answer:** Dependency layers change less often than source, so rebuilds reuse
cache and are faster.

**Intermediate:** Why run the container as a non-root user?  
**Answer:** A container breakout maps to an unprivileged host user, limiting
damage.

**Advanced:** Why wait for a database before starting the app?  
**Answer:** Failing fast on a missing dependency gives clear logs and prevents
half-started services. Health-gated startup is the container-level version of
readiness probes.

**Scenario:** Nginx returns 502 but the API container is "Up". What do you check?  
**Answer:** API healthcheck, application logs, port binding, and whether the
proxy target matches the actual listen address.
