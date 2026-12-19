'use strict';

const DEFAULT_PORT = 3000;

function parsePort(value, fallback) {
  if (value === undefined || value === '') {
    return fallback;
  }

  const port = Number(value);
  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    throw new Error(`Invalid PORT: ${value}`);
  }

  return port;
}

function parsePositiveInt(value, fallback, label) {
  if (value === undefined || value === '') {
    return fallback;
  }

  const parsed = Number(value);
  if (!Number.isInteger(parsed) || parsed < 1) {
    throw new Error(`Invalid ${label}: ${value}`);
  }

  return parsed;
}

const databaseUrl = process.env.DATABASE_URL || '';

const config = Object.freeze({
  nodeEnv: process.env.NODE_ENV || 'development',
  host: process.env.HOST || '127.0.0.1',
  port: parsePort(process.env.PORT, DEFAULT_PORT),
  serviceName: process.env.SERVICE_NAME || 'forgeops-task-api',
  appVersion: process.env.APP_VERSION || '0.1.0',
  logLevel: process.env.LOG_LEVEL || 'info',
  databaseUrl,
  dbDriver: process.env.DB_DRIVER || (databaseUrl ? 'postgres' : 'memory'),
  dbPoolMax: parsePositiveInt(process.env.DB_POOL_MAX, 10, 'DB_POOL_MAX'),
  dbPoolIdleTimeoutMs: parsePositiveInt(process.env.DB_POOL_IDLE_MS, 30000, 'DB_POOL_IDLE_MS'),
  dbConnectionTimeoutMs: parsePositiveInt(process.env.DB_CONNECTION_TIMEOUT_MS, 5000, 'DB_CONNECTION_TIMEOUT_MS')
});

module.exports = { config };
