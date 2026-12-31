#!/usr/bin/env sh
set -eu

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
    echo "[catrina-api] Ejecutando migraciones de base de datos (alembic upgrade head)..."
    alembic upgrade head
fi

exec uvicorn app.main:app \
    --host "${API_HOST:-0.0.0.0}" \
    --port "${API_PORT:-8000}" \
    --proxy-headers
