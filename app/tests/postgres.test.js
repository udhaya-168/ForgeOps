'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { config } = require('../src/config');
const repository = require('../src/repositories');
const { close } = require('../src/db/pool');

const withDb = config.dbDriver === 'postgres' ? test : test.skip;

if (config.dbDriver === 'postgres') {
  test.beforeEach(async () => {
    await repository.clear();
  });

  test.after(async () => {
    await close();
  });
}

withDb('postgres repository supports full CRUD', async () => {
  const created = await repository.create({
    title: 'Persisted task',
    description: 'db',
    completed: false
  });
  assert.ok(created.id);
  assert.equal(created.title, 'Persisted task');
  assert.equal(created.description, 'db');
  assert.ok(created.created_at);

  const listed = await repository.list();
  assert.equal(listed.length, 1);
  assert.equal(listed[0].id, created.id);

  const fetched = await repository.findById(created.id);
  assert.equal(fetched.description, 'db');

  // A false value must be preserved, not treated as "not provided".
  const disabled = await repository.update(created.id, { completed: false });
  assert.equal(disabled.completed, false);

  const updated = await repository.update(created.id, { completed: true });
  assert.equal(updated.completed, true);
  assert.notEqual(updated.updated_at, created.updated_at);

  assert.equal(await repository.remove(created.id), true);
  assert.equal(await repository.findById(created.id), null);
});

withDb('postgres repository reports missing records without throwing', async () => {
  assert.equal(await repository.update('missing', { title: 'x' }), null);
  assert.equal(await repository.remove('missing'), false);
});

withDb('postgres repository clear removes all tasks', async () => {
  await repository.create({ title: 'one' });
  await repository.create({ title: 'two' });
  assert.equal((await repository.list()).length, 2);

  await repository.clear();
  assert.equal((await repository.list()).length, 0);
});
