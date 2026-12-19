'use strict';

const { randomUUID } = require('node:crypto');

const tasks = new Map();

function clone(task) {
  return task ? { ...task } : null;
}

async function create(data) {
  const now = new Date().toISOString();
  const task = {
    id: randomUUID(),
    title: data.title,
    description: data.description || '',
    completed: data.completed ?? false,
    created_at: now,
    updated_at: now
  };

  tasks.set(task.id, task);
  return clone(task);
}

async function list() {
  return [...tasks.values()].map(clone);
}

async function findById(id) {
  return clone(tasks.get(id));
}

async function update(id, patch) {
  const current = tasks.get(id);
  if (!current) {
    return null;
  }

  const updated = {
    ...current,
    ...patch,
    updated_at: new Date().toISOString()
  };

  tasks.set(id, updated);
  return clone(updated);
}

async function remove(id) {
  return tasks.delete(id);
}

// Test-only helper. Not exposed through the HTTP API.
async function clear() {
  tasks.clear();
}

module.exports = {
  create,
  list,
  findById,
  update,
  remove,
  clear
};
