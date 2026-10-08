#!/bin/sh
set -e

case "$1" in
  api)
    alembic upgrade head
    exec uvicorn app.main:app --host 0.0.0.0 --port 8000 \
      --workers "${API_WORKERS:-2}" --proxy-headers --forwarded-allow-ips "*" --no-access-log
    ;;
  api-dev)
    alembic upgrade head
    exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --reload-dir app \
      --proxy-headers --forwarded-allow-ips "*" --no-access-log
    ;;
  worker)
    exec python -m app.worker.runner
    ;;
  *)
    exec "$@"
    ;;
esac
