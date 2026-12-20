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

## Practical commands

```bash
cd containers
: "${POSTGRES_PASSWORD:?export POSTGRES_PASSWORD first}"
podman-compose -f compose.yml build
podman-compose -f compose.yml up -d
podman ps --format '{{.Names}} {{.Status}}'
curl -fsS http://127.0.0.1:8080/health | python3 -m json.tool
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
| `HEALTHCHECK ... ignored` warning | Podman OCI image format | Compose-level healthchecks still apply |
| CNI firewall version warning | Podman 3.4 plugin mismatch | Harmless with host networking |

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
