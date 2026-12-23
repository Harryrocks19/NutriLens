#!/bin/sh
set -e

echo "Running database migrations..."

if [ -n "${DATABASE_URL:-}" ]; then
  echo "Acquiring migration lock and running alembic..."
  python /app/run_migrations.py
  MIGRATION_EXIT=$?
  if [ $MIGRATION_EXIT -ne 0 ]; then
    echo "Migration failed with exit code $MIGRATION_EXIT. Aborting startup."
    exit $MIGRATION_EXIT
  fi
  echo "Migration lock released."
else
  # No DATABASE_URL (e.g. SQLite development) - run migration without lock
  echo "No DATABASE_URL set. Running alembic without advisory lock..."
  alembic upgrade head
fi

echo "Migrations complete. Starting application..."
exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1
