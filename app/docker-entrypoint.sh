#!/bin/sh
set -eu

# Wait for PostgreSQL before running migrations. Readiness is checked with
# the same credentials the application will use.
echo "waiting for database..."
until node -e "const { Client } = require('pg'); const c = new Client({ connectionString: process.env.DATABASE_URL }); c.connect().then(() => c.end()).then(() => process.exit(0)).catch(() => process.exit(1));"; do
  sleep 2
done

echo "running migrations..."
npm run db:migrate

echo "starting API..."
exec node src/server.js
