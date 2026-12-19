'use strict';

const { config } = require('../config');

function notFound(req, res) {
  res.status(404).json({
    error: {
      code: 'NOT_FOUND',
      message: 'Resource not found',
      request_id: req.requestId || null,
      ...(config.nodeEnv !== 'production' ? { path: req.originalUrl } : {})
    }
  });
}

module.exports = { notFound };
