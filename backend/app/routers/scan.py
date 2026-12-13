from fastapi import APIRouter, Query, UploadFile, File

from app.core.dependencies import CurrentUserId, DbSession
from app.core.responses import success
from app.schemas.scan import ExtractedFieldsUpdate, ScanCreate
from app.services.scan_service import ScanService
from app.services.scoring_service import ScoringService

router = APIRouter(prefix="/scans", tags=["scans"])

_MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB


@router.post("", summary="Create scan session")
def create_scan(body: ScanCreate, user_id: CurrentUserId, db: DbSession):
    return success(ScanService(db).create_scan(user_id, body).model_dump())


@router.get("", summary="List scan history")
def list_scans(
    user_id: CurrentUserId,
    db: DbSession,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    return success([s.model_dump() for s in ScanService(db).list_scans(user_id, limit=limit, offset=offset)])


@router.get("/{scan_id}", summary="Get scan")
def get_scan(scan_id: str, user_id: CurrentUserId, db: DbSession):
    return success(ScanService(db).get_scan(user_id, scan_id).model_dump())


@router.post("/{scan_id}/image", summary="Upload label image")
async def upload_image(
    scan_id: str,
    user_id: CurrentUserId,
    db: DbSession,
    file: UploadFile = File(...),
):
    content = await file.read(_MAX_IMAGE_BYTES)
    return success(ScanService(db).save_image(
        user_id, scan_id, content, file.filename or "label.jpg",
        content_type=file.content_type,
    ).model_dump())


@router.post("/{scan_id}/ocr", summary="Trigger OCR")
def trigger_ocr(scan_id: str, user_id: CurrentUserId, db: DbSession):
    return success(ScanService(db).trigger_ocr(user_id, scan_id).model_dump())


@router.patch("/{scan_id}/extracted-fields", summary="Confirm/correct extracted fields")
def update_extracted_fields(
    scan_id: str,
    body: ExtractedFieldsUpdate,
    user_id: CurrentUserId,
    db: DbSession,
):
    return success(ScanService(db).update_extracted_fields(user_id, scan_id, body).model_dump())


@router.post("/{scan_id}/analyze", summary="Start analysis")
def analyze(scan_id: str, user_id: CurrentUserId, db: DbSession):
    return success(ScanService(db).analyze(user_id, scan_id).model_dump())


@router.get("/{scan_id}/analysis", summary="Get analysis result")
def get_analysis(scan_id: str, user_id: CurrentUserId, db: DbSession):
    return success(ScoringService(db).get_analysis_result(user_id, scan_id))
