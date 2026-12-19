'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { createApp } = require('../src/app');
const { config } = require('../src/config');

let server;
let baseUrl;

test.before(async () => {
  const app = createApp();
  await new Promise((resolve) => {
    server = app.listen(0, '127.0.0.1', resolve);
  });
  const { port } = server.address();
  baseUrl = `http://127.0.0.1:${port}`;
});

test.after(async () => {
  await new Promise((resolve, reject) => {
    server.close((err) => (err ? reject(err) : resolve()));
  });
});

test('GET /health returns ok status', async () => {
  const res = await fetch(`${baseUrl}/health`);
  assert.equal(res.status, 200);
  assert.match(res.headers.get('content-type') || '', /application\/json/);

  const body = await res.json();
  assert.equal(body.status, 'ok');
  assert.equal(body.version, config.appVersion);
  assert.equal(body.checks.app, 'ok');
  assert.equal(body.checks.database, config.dbDriver === 'postgres' ? 'postgres' : 'memory');
  assert.ok(res.headers.get('x-request-id'));
});

test('GET /ready returns ready in memory mode', async () => {
  const res = await fetch(`${baseUrl}/ready`);
  assert.equal(res.status, 200);

  const body = await res.json();
  assert.equal(body.status, 'ready');
  assert.equal(body.checks.app, 'ok');
  assert.equal(body.checks.database, config.dbDriver === 'postgres' ? 'postgres' : 'memory');
});

test('GET /version returns running version', async () => {
  const res = await fetch(`${baseUrl}/version`);
  assert.equal(res.status, 200);

  const body = await res.json();
  assert.equal(body.name, config.serviceName);
  assert.equal(body.version, config.appVersion);
  assert.equal(body.node, process.version);
});

test('GET /metrics exposes Prometheus text', async () => {
  const res = await fetch(`${baseUrl}/metrics`);
  assert.equal(res.status, 200);
  assert.match(res.headers.get('content-type') || '', /text\/plain/);

  const body = await res.text();
  assert.match(body, /http_requests_total/);
  assert.match(body, /forgeops_tasks_created_total/);
});

test('unknown route returns JSON 404 with request id', async () => {
  const res = await fetch(`${baseUrl}/does-not-exist`);
  assert.equal(res.status, 404);

  const body = await res.json();
  assert.equal(body.error.code, 'NOT_FOUND');
  assert.ok(body.error.request_id);
  assert.equal(res.headers.get('x-request-id'), body.error.request_id);
});
