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

Task CRUD endpoints are added in Phase 2.2. PostgreSQL persistence is added in Phase 3.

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

All responses include an `X-Request-Id` header for log correlation.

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
