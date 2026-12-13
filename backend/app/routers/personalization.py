from fastapi import APIRouter

from app.core.dependencies import CurrentUserId, DbSession
from app.core.responses import success
from app.services.personalization_service import PersonalizationService

router = APIRouter(prefix="/scans", tags=["personalization"])


@router.post("/{scan_id}/personalize", summary="Run personalization check on scan")
def personalize_scan(
    scan_id: str,
    user_id: CurrentUserId,
    db: DbSession,
):
    return success(PersonalizationService(db).personalize_scan(user_id, scan_id))