'use strict';

const express = require('express');
const controller = require('../controllers/tasks.controller');
const { validateCreate, validateUpdate } = require('../middleware/validate-task');
const { asyncHandler } = require('../utils/async-handler');

const router = express.Router();

router.post('/', validateCreate, asyncHandler(controller.create));
router.get('/', asyncHandler(controller.list));
router.get('/:id', asyncHandler(controller.getById));
router.patch('/:id', validateUpdate, asyncHandler(controller.update));
router.delete('/:id', asyncHandler(controller.remove));

module.exports = { taskRoutes: router };
