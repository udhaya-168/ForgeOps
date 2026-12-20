# ForgeOps Platform API

FastAPI service that aggregates the local ForgeOps stack for the developer
portal. It is the only component that talks to Gitea, Jenkins, Prometheus,
Loki, Alertmanager and the rootless Podman socket; the browser never receives
service credentials. Users and audit events are persisted in PostgreSQL when
`FORGEOPS_DATABASE_URL` is configured, with SQLite as the lightweight local
fallback.

## Run

```bash
cd apps/platform-api
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env          # then set FORGEOPS_JWT_SECRET and FORGEOPS_ADMIN_PASSWORD
chmod 600 .env
.venv/bin/python -m app.migrate   # optional: startup also applies migrations
.venv/bin/python -m app       # http://127.0.0.1:8090/docs
```

Or use the helper:

```bash
./scripts/platform-api.sh start
./scripts/platform-api.sh status
./scripts/platform-api.sh logs
./scripts/platform-api.sh stop
```

## Endpoints

| Method | Path | Role | Purpose |
|---|---|---|---|
| GET | `/healthz` | public | Liveness for Nginx/containers |
| GET | `/readyz` | public | Readiness check that pings the database |
| POST | `/api/v1/auth/login` | public | Password login, returns a JWT |
| GET | `/api/v1/auth/me` | viewer+ | Current user |
| GET | `/api/v1/health` | viewer+ | Aggregated status of all six services |
| GET | `/api/v1/health/{service}` | viewer+ | One service probe |
| GET | `/api/v1/users` | admin | Local users |
| GET | `/api/v1/audit` | admin | Audit trail |

Roles are hierarchical: `viewer` < `developer` < `admin`.

## Database

- **Runtime:** set `FORGEOPS_DATABASE_URL=postgresql://...` to use PostgreSQL.
  Keep the URL in a git-ignored `.env` (mode `600`) or environment variable;
  it may contain a password and must never be committed or logged.
- **Local/tests:** when `FORGEOPS_DATABASE_URL` is empty, the API uses the
  SQLite file at `FORGEOPS_DATABASE_PATH`.
- **Migrations:** versioned SQL files live in `migrations/sqlite/` and
  `migrations/postgres/`; applied versions are recorded in
  `schema_migrations`. Startup applies pending migrations automatically, or run
  `.venv/bin/python -m app.migrate` explicitly.

Container runtime (through the portal Nginx on `127.0.0.1:8080`):

```bash
cp containers/.env.example containers/.env  # fill secrets, then chmod 600
./scripts/deploy-podman.sh
curl -fsS http://127.0.0.1:8080/healthz
curl -fsS http://127.0.0.1:8080/readyz
```

The container image is built from `Containerfile`; see
`docs/containerization.md` for the compose stack and credential rotation.

## Test

```bash
cd apps/platform-api
.venv/bin/pytest
```

By default, 70 tests run against temporary SQLite databases, a 100k-iteration
PBKDF2 cost and `httpx.MockTransport`, so they never touch the running stack.
One PostgreSQL integration test is skipped unless
`FORGEOPS_TEST_DATABASE_URL` points to a disposable database whose name
contains `test`.

## Security notes

- Passwords: PBKDF2-HMAC-SHA256, random 16-byte salt, 600k iterations.
- Tokens: HS256 JWT with issuer/audience checks and a configurable TTL.
- Login throttling: 5 failures per username + address in 5 minutes.
- Unknown usernames are verified against a dummy hash to reduce timing leaks.
- Audit events record logins (success and failure) with actor and client IP.
- The API binds to loopback only and sets `nosniff`, `DENY` framing,
  `no-referrer` and `no-store` headers.
- `FORGEOPS_JWT_SECRET` must be explicitly set to at least 32 random
  characters; there is no ephemeral development fallback. Known placeholder
  passwords and passwords shorter than 12 characters are rejected at startup.
- `FORGEOPS_DATABASE_URL` only accepts `postgresql://` or `postgres://` URLs;
  `/readyz` reports only readiness and dialect, never the URL.
- Copy `.env.example` to `.env`, set strong values, and run `chmod 600 .env`.
