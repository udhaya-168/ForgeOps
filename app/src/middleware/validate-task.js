'use strict';

const { AppError } = require('../utils/app-error');

const ALLOWED_FIELDS = new Set(['title', 'description', 'completed']);

function validationError(message) {
  return new AppError(400, 'VALIDATION_ERROR', message);
}

function ensureObject(body) {
  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    throw validationError('Request body must be a JSON object');
  }
}

function rejectUnknownFields(body) {
  const unknown = Object.keys(body).filter((key) => !ALLOWED_FIELDS.has(key));
  if (unknown.length > 0) {
    throw validationError(`Unknown field(s): ${unknown.join(', ')}`);
  }
}

function validateTitle(value) {
  if (typeof value !== 'string' || value.trim().length === 0) {
    throw validationError('title is required and must be a non-empty string');
  }
  if (value.trim().length > 120) {
    throw validationError('title must be at most 120 characters');
  }
  return value.trim();
}

function validateDescription(value) {
  if (typeof value !== 'string') {
    throw validationError('description must be a string');
  }
  if (value.length > 500) {
    throw validationError('description must be at most 500 characters');
  }
  return value;
}

function validateCompleted(value) {
  if (typeof value !== 'boolean') {
    throw validationError('completed must be a boolean');
  }
  return value;
}

function validateCreate(req, res, next) {
  try {
    ensureObject(req.body);
    rejectUnknownFields(req.body);

    if (!Object.prototype.hasOwnProperty.call(req.body, 'title')) {
      throw validationError('title is required');
    }

    const input = {
      title: validateTitle(req.body.title),
      description: '',
      completed: false
    };

    if (Object.prototype.hasOwnProperty.call(req.body, 'description')) {
      input.description = validateDescription(req.body.description);
    }

    if (Object.prototype.hasOwnProperty.call(req.body, 'completed')) {
      input.completed = validateCompleted(req.body.completed);
    }

    req.validatedTask = input;
    next();
  } catch (err) {
    next(err);
  }
}

function validateUpdate(req, res, next) {
  try {
    ensureObject(req.body);
    rejectUnknownFields(req.body);

    const keys = Object.keys(req.body);
    if (keys.length === 0) {
      throw validationError('At least one field is required');
    }

    const patch = {};

    if (keys.includes('title')) {
      patch.title = validateTitle(req.body.title);
    }

    if (keys.includes('description')) {
      patch.description = validateDescription(req.body.description);
    }

    if (keys.includes('completed')) {
      patch.completed = validateCompleted(req.body.completed);
    }

    req.validatedPatch = patch;
    next();
  } catch (err) {
    next(err);
  }
}

module.exports = {
  validateCreate,
  validateUpdate
};
