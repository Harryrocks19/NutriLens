"""Run Alembic migrations with PostgreSQL advisory lock for cross-container coordination.

This script is called by entrypoint.sh before starting Uvicorn. It:
1. Connects to the database using DATABASE_URL
2. Acquires a PostgreSQL session-level advisory lock (pg_advisory_lock)
3. Runs `alembic upgrade head` via subprocess
4. Propagates Alembic's exit code to the parent shell
5. Releases the advisory lock in a finally block

If DATABASE_URL is not set or is not a PostgreSQL URL (e.g. SQLite for development),
the script runs `alembic upgrade head` without the advisory lock.

Exit codes:
  0 - Migration succeeded (or no DATABASE_URL set)
  1 - Migration failed
  2 - Database connection failed
"""

import os
import subprocess
import sys
from urllib.parse import urlparse

from sqlalchemy import create_engine, text


def is_postgresql_url(database_url: str) -> bool:
    """Check if the DATABASE_URL is a PostgreSQL connection string."""
    try:
        parsed = urlparse(database_url)
        return parsed.scheme in ("postgresql", "postgres")
    except Exception:
        return False


def run_migrations_with_lock(database_url: str) -> int:
    """Acquire PostgreSQL advisory lock, run alembic, release lock, return exit code."""
    engine = create_engine(database_url, pool_pre_ping=True)

    try:
        with engine.connect() as conn:
            # Acquire session-level advisory lock. Lock ID 12345 is arbitrary but
            # consistent across all container instances. The lock is held for the
            # duration of this database session.
            conn.execute(text("SELECT pg_advisory_lock(12345)"))
            try:
                # Run alembic upgrade head as a subprocess so its exit code
                # is properly propagated. We use the same DATABASE_URL env var
                # that alembic reads from its environment.
                result = subprocess.run(
                    [sys.executable, "-m", "alembic", "upgrade", "head"],
                    env=os.environ.copy(),
                    capture_output=True,
                    text=True,
                )
                # Print alembic output for debugging
                if result.stdout:
                    print(result.stdout, end="")
                if result.stderr:
                    print(result.stderr, end="", file=sys.stderr)
                return result.returncode
            finally:
                # Always release the lock, even if migration fails
                conn.execute(text("SELECT pg_advisory_unlock(12345)"))
    except Exception as exc:
        print(f"Database connection or lock acquisition failed: {exc}", file=sys.stderr)
        return 2


def run_migrations_without_lock() -> int:
    """Run alembic upgrade head without advisory lock (SQLite/dev mode)."""
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
    )
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    return result.returncode


def main() -> None:
    database_url = os.environ.get("DATABASE_URL")

    if not database_url:
        print("No DATABASE_URL set. Running alembic without advisory lock...")
        sys.exit(run_migrations_without_lock())

    if is_postgresql_url(database_url):
        print("Acquiring migration lock and running alembic...")
        exit_code = run_migrations_with_lock(database_url)
        sys.exit(exit_code)
    else:
        print("Non-PostgreSQL DATABASE_URL detected. Running alembic without advisory lock...")
        sys.exit(run_migrations_without_lock())


if __name__ == "__main__":
    main()