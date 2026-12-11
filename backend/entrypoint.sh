#!/bin/sh
set -eu

python - <<'PY'
import os
import sys
import time

import psycopg

url = os.environ.get("DATABASE_URL", "")
if not url.startswith(("postgres://", "postgresql://")):
    sys.exit(0)
if url.startswith("postgres://"):
    url = "postgresql://" + url.removeprefix("postgres://")

last_error = None
for _ in range(30):
    try:
        with psycopg.connect(url, connect_timeout=2) as conn:
            conn.execute("SELECT 1")
        break
    except psycopg.Error as exc:
        last_error = exc
        time.sleep(1)
else:
    print("Postgres did not become ready", file=sys.stderr)
    print(last_error, file=sys.stderr)
    sys.exit(1)
PY

python manage.py migrate --noinput
exec gunicorn config.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers "${WEB_CONCURRENCY:-2}" \
    --graceful-timeout 30 \
    --access-logfile - \
    --error-logfile -
