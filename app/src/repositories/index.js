'use strict';

const { config } = require('../config');
const memory = require('./memory-task.repository');

// The service depends on this contract, not on a concrete implementation.
// Swapping storage never changes routes, controllers, or validation.
const repository = config.dbDriver === 'postgres'
  ? require('./postgres-task.repository')
  : memory;

module.exports = repository;
