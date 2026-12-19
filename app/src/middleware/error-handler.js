'use strict';

const { logger } = require('../logger');
const { config } = require('../config');

// Express identifies error middleware by its four-argument signature.
function errorHandler(err, req, res, next) {
  const requestId = req.requestId || null;
  const status = Number.isInteger(err.status) ? err.status : 500;
  const code = err.code || (status === 500 ? 'INTERNAL_ERROR' : 'REQUEST_ERROR');
  const message = status === 500 && config.nodeEnv === 'production'
    ? 'Internal server error'
    : (err.message || 'Request failed');

  if (status >= 500) {
    logger.error(
      { err: { message: err.message, stack: err.stack }, req: { id: requestId } },
      'request failed'
    );
  } else {
    logger.warn(
      { err: { message: err.message }, req: { id: requestId } },
      'request rejected'
    );
  }

  if (res.headersSent) {
    return next(err);
  }

  res.status(status).json({
    error: {
      code,
      message,
      request_id: requestId
    }
  });
}

module.exports = { errorHandler };
