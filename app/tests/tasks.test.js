'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { createApp } = require('../src/app');
const repository = require('../src/repositories/memory-task.repository');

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

test.beforeEach(async () => {
  await repository.clear();
});

test.after(async () => {
  await new Promise((resolve, reject) => {
    server.close((err) => (err ? reject(err) : resolve()));
  });
});

async function createTask(overrides = {}) {
  const res = await fetch(`${baseUrl}/tasks`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ title: 'Test task', ...overrides })
  });
  assert.equal(res.status, 201);
  return res.json();
}

async function sendJson(method, path, body) {
  return fetch(`${baseUrl}${path}`, {
    method,
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body)
  });
}

test('POST /tasks creates a task with id and timestamps', async () => {
  const task = await createTask({ title: 'Write runbook', completed: false });

  assert.ok(task.id);
  assert.equal(task.title, 'Write runbook');
  assert.equal(task.description, '');
  assert.equal(task.completed, false);
  assert.ok(task.created_at);
  assert.ok(task.updated_at);
});

test('GET /tasks lists created tasks', async () => {
  const created = await createTask();

  const res = await fetch(`${baseUrl}/tasks`);
  assert.equal(res.status, 200);

  const tasks = await res.json();
  assert.equal(tasks.length, 1);
  assert.equal(tasks[0].id, created.id);
});

test('GET /tasks/:id returns existing and 404 for unknown', async () => {
  const created = await createTask();

  const found = await fetch(`${baseUrl}/tasks/${created.id}`);
  assert.equal(found.status, 200);
  assert.equal((await found.json()).id, created.id);

  const missing = await fetch(`${baseUrl}/tasks/does-not-exist`);
  assert.equal(missing.status, 404);
  assert.equal((await missing.json()).error.code, 'NOT_FOUND');
});

test('PATCH /tasks/:id updates allowed fields', async () => {
  const created = await createTask();

  const res = await sendJson('PATCH', `/tasks/${created.id}`, { completed: true });
  assert.equal(res.status, 200);

  const updated = await res.json();
  assert.equal(updated.completed, true);
  assert.equal(updated.title, created.title);
  assert.notEqual(updated.updated_at, created.updated_at);
});

test('DELETE /tasks/:id returns 204 then 404', async () => {
  const created = await createTask();

  const deleted = await fetch(`${baseUrl}/tasks/${created.id}`, { method: 'DELETE' });
  assert.equal(deleted.status, 204);
  assert.equal(await deleted.text(), '');

  const second = await fetch(`${baseUrl}/tasks/${created.id}`, { method: 'DELETE' });
  assert.equal(second.status, 404);
});

test('validation rejects missing title', async () => {
  const res = await sendJson('POST', '/tasks', { description: 'no title' });
  assert.equal(res.status, 400);

  const body = await res.json();
  assert.equal(body.error.code, 'VALIDATION_ERROR');
  assert.match(body.error.message, /title/);
});

test('validation rejects invalid completed type', async () => {
  const res = await sendJson('POST', '/tasks', { title: 'Bad type', completed: 'yes' });
  assert.equal(res.status, 400);
  assert.equal((await res.json()).error.code, 'VALIDATION_ERROR');
});

test('validation rejects unknown fields', async () => {
  const res = await sendJson('POST', '/tasks', { title: 'Unknown', owner: 'alice' });
  assert.equal(res.status, 400);
  assert.match((await res.json()).error.message, /owner/);
});

test('PATCH with empty body is rejected', async () => {
  const created = await createTask();
  const res = await sendJson('PATCH', `/tasks/${created.id}`, {});
  assert.equal(res.status, 400);
  assert.equal((await res.json()).error.code, 'VALIDATION_ERROR');
});

test('create increments the task counter metric', async () => {
  await createTask({ title: 'Metric check' });

  const res = await fetch(`${baseUrl}/metrics`);
  const body = await res.text();
  assert.match(body, /forgeops_tasks_created_total\{[^}]*\} [1-9][0-9]*/);
});
