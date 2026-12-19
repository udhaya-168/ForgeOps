'use strict';

const express = require('express');
const { requestContext } = require('./middleware/request-context');
const { notFound } = require('./middleware/not-found');
const { errorHandler } = require('./middleware/error-handler');
const { systemRoutes } = require('./routes/system.routes');
const { taskRoutes } = require('./routes/tasks.routes');

function createApp() {
  const app = express();

  app.disable('x-powered-by');
  app.use(requestContext);
  app.use(express.json({ limit: '16kb' }));

  app.use('/', systemRoutes);
  app.use('/tasks', taskRoutes);

  app.use(notFound);
  app.use(errorHandler);

  return app;
}

module.exports = { createApp };
