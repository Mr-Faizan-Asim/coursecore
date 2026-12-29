#!/bin/sh
# Container entrypoint.
#
#   web      – wait for the DB, migrate (optional), seed (optional), run gunicorn
#   worker   – Celery worker
#   beat     – Celery beat scheduler
#   migrate  – run migrations and exit (Kubernetes Job / CI)
#   *        – any other command is executed as-is (e.g. "python manage.py shell")
set -eu

wait_for_db() {
  python - <<'PY'
import os, sys, time
import django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")
django.setup()
from django.db import connection
for attempt in range(60):
    try:
        connection.ensure_connection()
        print("Database is ready.")
        sys.exit(0)
    except Exception as exc:  # noqa: BLE001
        print(f"Waiting for database ({attempt + 1}/60): {exc.__class__.__name__}")
        time.sleep(2)
sys.exit("Database never became available.")
PY
}

case "${1:-web}" in
  web)
    wait_for_db
    if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
      python manage.py migrate --noinput
    fi
    if [ "${SEED_DEMO_DATA:-false}" = "true" ]; then
      python manage.py seed_demo --force
    fi
    exec gunicorn config.wsgi:application -c gunicorn.conf.py
    ;;
  worker)
    wait_for_db
    exec celery -A config worker --loglevel="${LOG_LEVEL:-info}" --concurrency="${CELERY_CONCURRENCY:-2}"
    ;;
  beat)
    wait_for_db
    exec celery -A config beat --loglevel="${LOG_LEVEL:-info}" --schedule=/tmp/celerybeat-schedule
    ;;
  migrate)
    wait_for_db
    exec python manage.py migrate --noinput
    ;;
  *)
    exec "$@"
    ;;
esac
