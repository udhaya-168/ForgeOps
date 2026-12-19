'use strict';

const { createApp } = require('./app');
const { config } = require('./config');
const { logger } = require('./logger');

const app = createApp();

const server = app.listen(config.port, config.host, () => {
  logger.info(
    { host: config.host, port: config.port },
    'server started'
  );
});

function shutdown(signal) {
  logger.info({ signal }, 'shutdown requested');

  server.close((err) => {
    if (err) {
      logger.error({ err: { message: err.message } }, 'shutdown failed');
      process.exitCode = 1;
      return;
    }

    logger.info('server stopped');
    process.exit(process.exitCode || 0);
  });
}

process.on('SIGTERM', () => shutdown('SIGTERM'));
process.on('SIGINT', () => shutdown('SIGINT'));

module.exports = { server };
