import logging

from fastapi import APIRouter
from sqlalchemy import text

from app.core.dependencies import DbSession
from app.core.responses import success
from app.schemas.common import HealthSchema

router = APIRouter(tags=["system"])
logger = logging.getLogger("nutrilens.health")


@router.get("/health", summary="Health check")
def health_check(db: DbSession):
    db_status = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.warning("Database health check failed")
        db_status = "unavailable"

    return success(
        HealthSchema(status="ok", version="0.1.0", database=db_status).model_dump()
    )
