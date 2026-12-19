'use strict';

const pino = require('pino');
const { config } = require('./config');

const logger = pino({
  name: config.serviceName,
  level: config.logLevel,
  base: {
    service: config.serviceName,
    version: config.appVersion,
    env: config.nodeEnv
  },
  redact: {
    paths: ['req.headers.authorization', 'req.headers.cookie', 'authorization', 'cookie'],
    censor: '[redacted]'
  },
  timestamp: pino.stdTimeFunctions.isoTime
});

module.exports = { logger };
