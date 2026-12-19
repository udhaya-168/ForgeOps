'use strict';

const client = require('prom-client');

const register = new client.Registry();
register.setDefaultLabels({ service: 'forgeops-task-api' });
client.collectDefaultMetrics({ register });

const httpRequestsTotal = new client.Counter({
  name: 'http_requests_total',
  help: 'Total number of HTTP requests',
  labelNames: ['method', 'route', 'status'],
  registers: [register]
});

const httpRequestDurationSeconds = new client.Histogram({
  name: 'http_request_duration_seconds',
  help: 'HTTP request duration in seconds',
  labelNames: ['method', 'route'],
  buckets: [0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5],
  registers: [register]
});

const tasksCreatedTotal = new client.Counter({
  name: 'forgeops_tasks_created_total',
  help: 'Total number of tasks created',
  registers: [register]
});

async function render() {
  return register.metrics();
}

module.exports = {
  register,
  httpRequestsTotal,
  httpRequestDurationSeconds,
  tasksCreatedTotal,
  render
};
