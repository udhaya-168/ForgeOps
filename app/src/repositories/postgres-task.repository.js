'use strict';

const { randomUUID } = require('node:crypto');
const { query } = require('../db/pool');

const COLUMNS = 'id, title, description, completed, created_at, updated_at';

function toTask(row) {
  if (!row) {
    return null;
  }

  return {
    id: row.id,
    title: row.title,
    description: row.description,
    completed: row.completed,
    created_at: new Date(row.created_at).toISOString(),
    updated_at: new Date(row.updated_at).toISOString()
  };
}

async function create(data) {
  const result = await query(
    `INSERT INTO tasks (id, title, description, completed)
     VALUES ($1, $2, $3, $4)
     RETURNING ${COLUMNS}`,
    [randomUUID(), data.title, data.description || '', data.completed ?? false]
  );
  return toTask(result.rows[0]);
}

async function list() {
  const result = await query(
    `SELECT ${COLUMNS} FROM tasks ORDER BY created_at, id`
  );
  return result.rows.map(toTask);
}

async function findById(id) {
  const result = await query(
    `SELECT ${COLUMNS} FROM tasks WHERE id = $1`,
    [id]
  );
  return toTask(result.rows[0]);
}

async function update(id, patch) {
  const result = await query(
    `UPDATE tasks
     SET title = COALESCE($2, title),
         description = COALESCE($3, description),
         completed = COALESCE($4, completed),
         updated_at = NOW()
     WHERE id = $1
     RETURNING ${COLUMNS}`,
    [
      id,
      patch.title ?? null,
      patch.description ?? null,
      typeof patch.completed === 'boolean' ? patch.completed : null
    ]
  );
  return toTask(result.rows[0]);
}

async function remove(id) {
  const result = await query('DELETE FROM tasks WHERE id = $1', [id]);
  return result.rowCount > 0;
}

// Test-only helper. Not exposed through the HTTP API.
async function clear() {
  await query('TRUNCATE tasks');
}

module.exports = {
  create,
  list,
  findById,
  update,
  remove,
  clear
};
