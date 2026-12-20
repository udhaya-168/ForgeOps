# ForgeOps Task Management API

Node.js + Express service for the ForgeOps platform.

The API provides:

- environment-based configuration
- structured JSON logging and request IDs
- Prometheus metrics
- health, readiness, version, and metrics endpoints
- consistent JSON error handling
- task CRUD with validation
- a repository contract with in-memory and PostgreSQL implementations
- automated tests with the Node.js built-in test runner

## Requirements

- Node.js 20 or newer (verified on Node 22)
- npm

## Setup

```bash
cd app
npm install
cp .env.example .env
```

Edit `.env` for local overrides. Never commit `.env`.

## Run

```bash
npm start
```

The API listens on `127.0.0.1:3000` by default.

## Test

```bash
npm test
```

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness — app process and configured storage driver |
| GET | `/ready` | Readiness — `200` when usable, `503` when DB is unavailable |
| GET | `/version` | Running service version |
| GET | `/metrics` | Prometheus metrics |
| POST | `/tasks` | Create a task |
| GET | `/tasks` | List all tasks |
| GET | `/tasks/:id` | Get one task |
| PATCH | `/tasks/:id` | Update one or more task fields |
| DELETE | `/tasks/:id` | Delete a task |

All responses include an `X-Request-Id` header for log correlation.

### Task examples

Create:

```bash
curl -s -X POST http://127.0.0.1:3000/tasks \
  -H 'Content-Type: application/json' \
  -d '{"title":"Prepare Grafana dashboard","description":"Phase 9"}' \
  | python3 -m json.tool
```

Update:

```bash
curl -s -X PATCH http://127.0.0.1:3000/tasks/<id> \
  -H 'Content-Type: application/json' \
  -d '{"completed":true}' | python3 -m json.tool
```

Delete:

```bash
curl -s -o /dev/null -w '%{http_code}\n' \
  -X DELETE http://127.0.0.1:3000/tasks/<id>
```

Expected delete status: `204`.

Validation rules:

- `title` is required on create, must be a non-empty string, max 120 characters.
- `description` is optional, max 500 characters.
- `completed` is optional and must be a boolean.
- `PATCH` requires at least one allowed field.
- Unknown fields return `400 VALIDATION_ERROR`.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `NODE_ENV` | `development` | Runtime environment |
| `HOST` | `127.0.0.1` | Bind address |
| `PORT` | `3000` | Bind port |
| `SERVICE_NAME` | `forgeops-task-api` | Logger/metric service name |
| `APP_VERSION` | `0.1.0` | Reported release version |
| `LOG_LEVEL` | `info` | Pino log level |
| `DB_DRIVER` | `memory` or `postgres` | Repository implementation; inferred from `DATABASE_URL` |
| `DATABASE_URL` | empty | PostgreSQL connection string |
| `DB_POOL_MAX` | `10` | Maximum pooled connections |
| `DB_POOL_IDLE_MS` | `30000` | Idle connection lifetime |
| `DB_CONNECTION_TIMEOUT_MS` | `5000` | Connection acquisition timeout |

`.env` is loaded automatically by the npm scripts using Node's
`--env-file-if-exists` flag. No dotenv package is needed.

## Database (Phase 3)

The in-memory repository is the default, so `npm test` needs no database.

To use PostgreSQL locally:

```bash
# From the repository root
: "${POSTGRES_PASSWORD:?set a strong POSTGRES_PASSWORD first}"
cd containers/postgres
podman-compose up -d

# From app/
cd ../../app
cat > .env <<EOF
DB_DRIVER=postgres
DATABASE_URL=postgres://forgeops:${POSTGRES_PASSWORD}@127.0.0.1:5432/forgeops
EOF
chmod 600 .env
npm run db:migrate
npm run test:db
npm start
```

Expected: `npm run test:db` runs three integration tests against real
PostgreSQL. `npm test` still runs the memory-mode suite.

Schema: [`db/migrations/001_create_tasks.sql`](db/migrations/001_create_tasks.sql).
It is idempotent and adds a trigger that maintains `updated_at`.

Liveness and readiness are deliberately separate: `/health` stays `200` even
if the database is down, while `/ready` returns `503` so orchestrators stop
sending traffic to the app.
