'use strict';

const express = require('express');
const { config } = require('../config');
const { render } = require('../metrics');

const router = express.Router();

router.get('/health', (req, res) => {
  res.status(200).json({
    status: 'ok',
    service: config.serviceName,
    version: config.appVersion,
    uptime_seconds: Number(process.uptime().toFixed(3)),
    checks: {
      app: 'ok'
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
