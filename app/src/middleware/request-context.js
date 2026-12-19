'use strict';

const { randomUUID } = require('node:crypto');
const { logger } = require('../logger');
const { httpRequestsTotal, httpRequestDurationSeconds } = require('../metrics');

function requestContext(req, res, next) {
  const requestId = req.get('x-request-id') || randomUUID();
  req.requestId = requestId;
  res.setHeader('X-Request-Id', requestId);

  const start = process.hrtime.bigint();

  res.on('finish', () => {
    const durationSeconds = Number(process.hrtime.bigint() - start) / 1e9;
    const route = req.route?.path || req.path || 'unmatched';

    httpRequestsTotal.inc({
      method: req.method,
      route,
      status: String(res.statusCode)
    });

    httpRequestDurationSeconds.observe(
      { method: req.method, route },
      durationSeconds
    );

    logger.info(
      {
        req: { id: requestId, method: req.method, path: req.originalUrl },
        res: { status: res.statusCode },
        duration_ms: Number((durationSeconds * 1000).toFixed(3))
      },
      'request completed'
    );
  });

  next();
}

module.exports = { requestContext };
