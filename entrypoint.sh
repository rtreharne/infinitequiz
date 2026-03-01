#!/bin/sh
set -e

python - <<'PY'
import os
import time
import django
from django.db import connections
from django.db.utils import OperationalError

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "infinitequiz.settings")
django.setup()

for attempt in range(60):
    try:
        connections["default"].cursor()
        break
    except OperationalError:
        time.sleep(1)
else:
    raise SystemExit("Database is not reachable after 60 seconds.")
PY

if [ "${RUN_MIGRATIONS:-0}" = "1" ]; then
  python manage.py migrate --noinput
fi

if [ "${RUN_COLLECTSTATIC:-0}" = "1" ]; then
  python manage.py collectstatic --noinput
fi

exec "$@"
