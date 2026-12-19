# ForgeOps Task Management API

Node.js + Express service for the ForgeOps platform.

Phase 2.1 currently provides the API foundation:

- environment-based configuration
- structured JSON logging
- request IDs
- Prometheus metrics
- health, version, and metrics endpoints
- consistent JSON error handling
- automated tests with the Node.js built-in test runner

Task CRUD endpoints are implemented with an in-memory repository. PostgreSQL
replaces the repository in Phase 3 without changing routes or controllers.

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
| GET | `/health` | Application health and uptime |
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
| `DATABASE_URL` | empty | Reserved for Phase 3 |
