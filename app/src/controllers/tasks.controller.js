'use strict';

const service = require('../services/tasks.service');

async function create(req, res) {
  const task = await service.create(req.validatedTask);
  res.status(201).location(`/tasks/${task.id}`).json(task);
}

async function list(req, res) {
  res.status(200).json(await service.list());
}

async function getById(req, res) {
  res.status(200).json(await service.getById(req.params.id));
}

async function update(req, res) {
  res.status(200).json(await service.update(req.params.id, req.validatedPatch));
}

async function remove(req, res) {
  await service.remove(req.params.id);
  res.status(204).end();
}

module.exports = {
  create,
  list,
  getById,
  update,
  remove
};
