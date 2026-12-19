'use strict';

const { config } = require('../config');
const { logger } = require('../logger');

let pool = null;

function isConfigured() {
  return config.dbDriver === 'postgres' && Boolean(config.databaseUrl);
}

function getPool() {
  if (!config.databaseUrl) {
    throw new Error('DATABASE_URL is not configured');
  }

  if (!pool) {
    const { Pool } = require('pg');
    pool = new Pool({
      connectionString: config.databaseUrl,
      max: config.dbPoolMax,
      idleTimeoutMillis: config.dbPoolIdleTimeoutMs,
      connectionTimeoutMillis: config.dbConnectionTimeoutMs
    });

    // An idle client error must not become an uncaught exception.
    pool.on('error', (err) => {
      logger.error({ err: { message: err.message } }, 'idle database client error');
    });
  }

  return pool;
}

async function query(text, params) {
  return getPool().query(text, params);
}

async function ping() {
  await query('SELECT 1');
  return true;
}

async function close() {
  if (!pool) {
    return;
  }
  const current = pool;
  pool = null;
  await current.end();
}

module.exports = {
  isConfigured,
  getPool,
  query,
  ping,
  close
};
