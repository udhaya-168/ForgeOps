'use strict';

const express = require('express');
const { config } = require('../config');
const { render } = require('../metrics');
const { ping } = require('../db/pool');

const router = express.Router();

function databaseCheck() {
  return config.dbDriver === 'postgres' ? 'postgres' : 'memory';
}

// Liveness: the process is alive. It must not depend on external systems.
router.get('/health', (req, res) => {
  res.status(200).json({
    status: 'ok',
    service: config.serviceName,
    version: config.appVersion,
    uptime_seconds: Number(process.uptime().toFixed(3)),
    checks: {
      app: 'ok',
      database: databaseCheck()
    }
  });
});

// Readiness: the app can serve traffic. An unavailable DB means no traffic.
router.get('/ready', async (req, res) => {
  if (config.dbDriver === 'postgres') {
    try {
      await ping();
    } catch (err) {
      return res.status(503).json({
        error: {
          code: 'NOT_READY',
          message: 'Database unavailable',
          request_id: req.requestId || null
        }
      });
    }
  }

  res.status(200).json({
    status: 'ready',
    service: config.serviceName,
    checks: {
      app: 'ok',
      database: databaseCheck()
    }
  });
});

router.get('/version', (req, res) => {
  res.status(200).json({
    name: config.serviceName,
    version: config.appVersion,
    node: process.version,
    env: config.nodeEnv
  });
});

router.get('/metrics', async (req, res, next) => {
  try {
    const body = await render();
    res.status(200);
    res.set('Content-Type', 'text/plain; version=0.0.4; charset=utf-8');
    res.send(body);
  } catch (err) {
    next(err);
  }
});

module.exports = { systemRoutes: router };
