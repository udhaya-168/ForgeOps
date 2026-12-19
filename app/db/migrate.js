'use strict';

const fs = require('node:fs/promises');
const path = require('node:path');
const { isConfigured, query, close } = require('../src/db/pool');

async function migrate() {
  if (!isConfigured()) {
    throw new Error('DATABASE_URL and DB_DRIVER=postgres are required for migrations');
  }

  const file = path.join(__dirname, 'migrations', '001_create_tasks.sql');
  const sql = await fs.readFile(file, 'utf8');
  await query(sql);
  return '001_create_tasks.sql applied';
}

if (require.main === module) {
  migrate()
    .then(async (message) => {
      console.log(message);
      await close();
    })
    .catch(async (err) => {
      console.error(err.message);
      await close();
      process.exitCode = 1;
    });
}

module.exports = { migrate };
