from fastapi import APIRouter

from app.core.dependencies import CurrentUserId, DbSession
from app.core.responses import success
from app.services.nutrition_service import NutritionService

router = APIRouter(prefix="/scans", tags=["nutrition"])


@router.post("/{scan_id}/parse-nutrition", summary="Parse nutrition from OCR text")
def parse_nutrition(
    scan_id: str,
    user_id: CurrentUserId,
    db: DbSession,
):
    return success(NutritionService(db).parse_scan_nutrition(user_id, scan_id))