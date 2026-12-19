'use strict';

const repository = require('../repositories/memory-task.repository');
const { tasksCreatedTotal } = require('../metrics');
const { AppError } = require('../utils/app-error');

async function create(input) {
  const task = await repository.create(input);
  tasksCreatedTotal.inc();
  return task;
}

async function list() {
  return repository.list();
}

async function getById(id) {
  const task = await repository.findById(id);
  if (!task) {
    throw new AppError(404, 'NOT_FOUND', 'Task not found');
  }
  return task;
}

async function update(id, patch) {
  const task = await repository.update(id, patch);
  if (!task) {
    throw new AppError(404, 'NOT_FOUND', 'Task not found');
  }
  return task;
}

async function remove(id) {
  const removed = await repository.remove(id);
  if (!removed) {
    throw new AppError(404, 'NOT_FOUND', 'Task not found');
  }
}

module.exports = {
  create,
  list,
  getById,
  update,
  remove
};
