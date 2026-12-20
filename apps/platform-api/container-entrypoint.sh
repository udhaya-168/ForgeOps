#!/bin/sh
set -eu

if [ -n "${FORGEOPS_DATABASE_URL:-}" ]; then
  echo "waiting for database..."
  until python - <<'PY'
import os
import sys

import psycopg

try:
    with psycopg.connect(os.environ["FORGEOPS_DATABASE_URL"], connect_timeout=3):
        pass
except Exception as exc:
    print(f"database not ready: {exc.__class__.__name__}", file=sys.stderr)
    raise SystemExit(1)
PY
  do
    sleep 2
  done
fi

echo "starting platform API..."
exec python -m app
