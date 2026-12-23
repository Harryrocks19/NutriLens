from fastapi import APIRouter, File, Query, UploadFile, status
from fastapi.responses import JSONResponse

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


@router.get("", summary="List scan history with cursor pagination")
def list_scans(
    user_id: CurrentUserId,
    db: DbSession,
    limit: int = Query(default=20, ge=1, le=100),
    cursor: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    status: str | None = Query(default=None),
):
    return success(ScanService(db).list_scans(
        user_id, limit=limit, cursor=cursor,
        date_from=date_from, date_to=date_to, status=status,
    ))


@router.get("/{scan_id}", summary="Get scan with analysis result")
def get_scan(scan_id: str, user_id: CurrentUserId, db: DbSession):
    return success(ScanService(db).get_scan(user_id, scan_id).model_dump())


@router.delete("/{scan_id}", summary="Delete a scan (cascade)")
def delete_scan(scan_id: str, user_id: CurrentUserId, db: DbSession):
    ScanService(db).delete_scan(user_id, scan_id)
    return success({"message": "Scan deleted successfully."})


@router.post("/{scan_id}/image", summary="Upload label image (front)")
async def upload_image(
    scan_id: str,
    user_id: CurrentUserId,
    db: DbSession,
    file: UploadFile = File(...),
    image_type: str = "front",
):
    content = await file.read(_MAX_IMAGE_BYTES + 1)
    if len(content) > _MAX_IMAGE_BYTES:
        return JSONResponse(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            content={
                "error": {
                    "code": "PAYLOAD_TOO_LARGE",
                    "message": "Image is too large. Please try another photo or reduce its size.",
                }
            },
        )
    return success(ScanService(db).save_image(
        user_id, scan_id, content, file.filename or "label.jpg",
        content_type=file.content_type, image_type=image_type,
    ).model_dump())


@router.post("/{scan_id}/image/additional", summary="Upload additional label image (e.g., back of package)")
async def upload_additional_image(
    scan_id: str,
    user_id: CurrentUserId,
    db: DbSession,
    file: UploadFile = File(...),
    image_type: str = "back",
):
    content = await file.read(_MAX_IMAGE_BYTES + 1)
    if len(content) > _MAX_IMAGE_BYTES:
        return JSONResponse(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            content={
                "error": {
                    "code": "PAYLOAD_TOO_LARGE",
                    "message": "Image is too large. Please try another photo or reduce its size.",
                }
            },
        )
    return success(ScanService(db).save_image(
        user_id, scan_id, content, file.filename or "label.jpg",
        content_type=file.content_type, image_type=image_type,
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
