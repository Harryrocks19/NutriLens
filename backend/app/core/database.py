import logging
import os
import time

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings
from app.core.metrics import (
    DB_QUERIES_TOTAL,
    DB_QUERY_DURATION_SECONDS,
    DB_QUERY_SLOW_TOTAL,
)

logger = logging.getLogger("nutrilens.database")

# Slow query threshold (seconds)
SLOW_QUERY_THRESHOLD = float(os.environ.get("NUTRILENS_SLOW_QUERY_THRESHOLD", "0.5"))

# Pool settings only apply to non-SQLite databases (PostgreSQL, etc.)
# SQLite's default pool (SingletonThreadPool/QueuePool) does not accept
# pool_size, max_overflow, pool_timeout, or pool_recycle.
_db_url = settings.database_url
_is_sqlite = _db_url.startswith("sqlite")

create_kwargs = {
    "pool_pre_ping": True,
    "echo": settings.debug,
}
if not _is_sqlite:
    create_kwargs.update(
        {
            "pool_size": 5,
            "max_overflow": 5,
            "pool_timeout": 30,
            "pool_recycle": 1800,
        }
    )

engine = create_engine(_db_url, **create_kwargs)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@event.listens_for(engine, "before_cursor_execute")
def receive_before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    conn.info.setdefault("query_start_time", []).append(time.monotonic())


@event.listens_for(engine, "after_cursor_execute")
def receive_after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    start_time = conn.info["query_start_time"].pop()
    duration = time.monotonic() - start_time

    # Extract table name from statement (best effort)
    table = _extract_table(statement)
    operation = statement.strip().split()[0].upper() if statement.strip() else "UNKNOWN"

    DB_QUERIES_TOTAL.labels(operation=operation, table=table).inc()
    DB_QUERY_DURATION_SECONDS.labels(operation=operation, table=table).observe(duration)

    if duration > SLOW_QUERY_THRESHOLD:
        DB_QUERY_SLOW_TOTAL.labels(operation=operation, table=table).inc()
        logger.warning(
            "Slow query detected: %.3fs %s %s",
            duration,
            operation,
            table,
            extra={
                "query": statement[:500],
                "duration_ms": round(duration * 1000, 2),
            },
        )


def _extract_table(statement: str) -> str:
    """Best-effort extraction of table name from SQL statement."""
    if not statement:
        return "unknown"
    stmt = statement.strip()
    parts = stmt.split()
    if len(parts) < 2:
        return "unknown"
    op = parts[0].upper()
    if op in ("SELECT", "INSERT", "UPDATE", "DELETE", "CREATE", "DROP", "ALTER"):
        # For SELECT: FROM <table>; INSERT: INTO <table>; UPDATE: <table> SET
        if op == "SELECT":
            for i, p in enumerate(parts):
                if p.upper() == "FROM" and i + 1 < len(parts):
                    return parts[i + 1].strip("`,[]\"()").split(".")[-1]
        elif op == "INSERT":
            for i, p in enumerate(parts):
                if p.upper() == "INTO" and i + 1 < len(parts):
                    return parts[i + 1].strip("`,[]\"()").split(".")[-1]
        elif op == "UPDATE":
            return parts[1].strip("`,[]\"()").split(".")[-1]
    return "unknown"


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
