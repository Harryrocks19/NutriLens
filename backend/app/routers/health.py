import logging
import shutil

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import text

from app.core.circuit_breaker import ollama_circuit_breaker
from app.core.dependencies import DbSession
from app.core.responses import success
from app.schemas.common import ComponentHealth, HealthSchema

router = APIRouter(tags=["system"])
logger = logging.getLogger("nutrilens.health")


def _check_ollama() -> str:
    """Check if Ollama is available (best effort, no exceptions)."""
    if ollama_circuit_breaker.state.value == "open":
        return "degraded"
    try:
        import httpx

        from app.core.config import settings
        with httpx.Client(timeout=2.0) as client:
            resp = client.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags")
            if resp.status_code == 200:
                return "ok"
            return "degraded"
    except Exception:
        return "unavailable"


def _check_disk() -> str:
    """Check disk space on the working directory."""
    try:
        total, used, free = shutil.disk_usage(".")
        free_percent = free / total * 100
        if free_percent < 5:
            return "critical"
        if free_percent < 15:
            return "warning"
        return "ok"
    except Exception:
        return "unknown"


def _check_memory() -> str:
    """Check available memory (best effort)."""
    try:
        import psutil
        mem = psutil.virtual_memory()
        if mem.percent > 95:
            return "critical"
        if mem.percent > 85:
            return "warning"
        return "ok"
    except Exception:
        return "unknown"


@router.get("/health", summary="Health check")
def health_check(db: DbSession):
    components = {}

    # Database
    db_status = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.warning("Database health check failed")
        db_status = "unavailable"
    components["database"] = ComponentHealth(status=db_status)

    # Ollama
    ollama_status = _check_ollama()
    components["ollama"] = ComponentHealth(status=ollama_status)

    # Circuit breaker
    cb_state = ollama_circuit_breaker.state.value
    components["circuit_breaker"] = ComponentHealth(
        status="ok" if cb_state == "closed" else ("warning" if cb_state == "half_open" else "critical")
    )

    # Disk
    components["disk"] = ComponentHealth(status=_check_disk())

    # Memory
    components["memory"] = ComponentHealth(status=_check_memory())

    # Overall status — only core infrastructure (database) affects overall.
    # Ollama, circuit breaker, disk, memory are informational — API has
    # fallback for LLM and can still serve requests without them.
    if db_status == "unavailable":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "DB_UNHEALTHY",
                "message": "Database is unavailable",
                "components": {name: c.model_dump() for name, c in components.items()},
            },
        )

    overall = "ok"

    return success(
        HealthSchema(
            status=overall,
            version="0.1.0",
            database=db_status,
            components={name: c.model_dump() for name, c in components.items()},
        ).model_dump()
    )
