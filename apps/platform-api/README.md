# ForgeOps Platform API

FastAPI service that aggregates the local ForgeOps stack for the developer
portal. It is the only component that talks to Gitea, Jenkins, Prometheus,
Loki, Alertmanager and the rootless Podman socket; the browser never receives
service credentials.

## Run

```bash
cd apps/platform-api
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env          # then set FORGEOPS_JWT_SECRET and FORGEOPS_ADMIN_PASSWORD
.venv/bin/python -m app       # http://127.0.0.1:8090/docs
# Then chmod 600 .env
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
| POST | `/api/v1/auth/login` | public | Password login, returns a JWT |
| GET | `/api/v1/auth/me` | viewer+ | Current user |
| GET | `/api/v1/health` | viewer+ | Aggregated status of all six services |
| GET | `/api/v1/health/{service}` | viewer+ | One service probe |
| GET | `/api/v1/users` | admin | Local users |
| GET | `/api/v1/audit` | admin | Audit trail |

Roles are hierarchical: `viewer` < `developer` < `admin`.

## Test

```bash
cd apps/platform-api
.venv/bin/pytest
```

Tests use a temporary SQLite database, a 100k-iteration PBKDF2 cost and
`httpx.MockTransport`, so they never touch the running stack.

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
- Copy `.env.example` to `.env`, set strong values, and run `chmod 600 .env`.
