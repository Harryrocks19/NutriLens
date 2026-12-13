import os
import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, OcrFailedError, InsufficientDataError
from app.models.analysis import AnalysisResult
from app.models.scan import Scan
from app.repositories.scan_repository import ScanRepository
from app.schemas.scan import AnalysisRead, ExtractedFieldsUpdate, ScanCreate, ScanRead

# Images stored locally during development; Phase 8 (OCR) will process them
_IMAGE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data", "images")


class ScanService:
    def __init__(self, db: Session):
        self.repo = ScanRepository(db)
        self.db = db

    def _get_owned(self, user_id: str, scan_id: str) -> Scan:
        scan = self.repo.get_by_id(scan_id)
        if not scan or scan.user_id != user_id:
            raise NotFoundError("Scan not found.")
        return scan

    def create_scan(self, user_id: str, data: ScanCreate) -> ScanRead:
        scan = self.repo.create(
            user_id=user_id,
            input_type=data.input_type,
            barcode=data.barcode,
        )
        return ScanRead.model_validate(scan)

    def get_scan(self, user_id: str, scan_id: str) -> ScanRead:
        return ScanRead.model_validate(self._get_owned(user_id, scan_id))

    def list_scans(self, user_id: str, limit: int = 20, offset: int = 0) -> list[ScanRead]:
        return [ScanRead.model_validate(s)
                for s in self.repo.list_by_user(user_id, limit=limit, offset=offset)]

    def save_image(self, user_id: str, scan_id: str, content: bytes, filename: str) -> ScanRead:
        scan = self._get_owned(user_id, scan_id)
        os.makedirs(_IMAGE_DIR, exist_ok=True)
        ext = os.path.splitext(filename)[-1].lower() or ".jpg"
        ref = f"{scan_id}{ext}"
        with open(os.path.join(_IMAGE_DIR, ref), "wb") as f:
            f.write(content)
        scan.image_ref = ref
        scan.status = "image_uploaded"
        self.db.commit()
        self.db.refresh(scan)
        return ScanRead.model_validate(scan)

    def trigger_ocr(self, user_id: str, scan_id: str) -> ScanRead:
        """
        OCR stub — marks scan as ocr_pending.
        Real OCR implementation is in Phase 8.
        """
        scan = self._get_owned(user_id, scan_id)
        if not scan.image_ref and not scan.barcode:
            raise InsufficientDataError("No image or barcode to process.")
        scan.status = "ocr_pending"
        self.db.commit()
        self.db.refresh(scan)
        return ScanRead.model_validate(scan)

    def update_extracted_fields(self, user_id: str, scan_id: str,
                                data: ExtractedFieldsUpdate) -> ScanRead:
        scan = self._get_owned(user_id, scan_id)
        if data.ingredients_raw:
            scan.raw_ocr_text = data.ingredients_raw
        scan.status = "fields_confirmed"
        self.db.commit()
        self.db.refresh(scan)
        return ScanRead.model_validate(scan)

    def analyze(self, user_id: str, scan_id: str) -> AnalysisRead:
        """
        Analysis stub — creates a placeholder AnalysisResult.
        Real scoring engine is in Phase 12.
        """
        scan = self._get_owned(user_id, scan_id)
        if scan.status not in ("fields_confirmed", "image_uploaded", "ocr_pending"):
            if not scan.barcode and not scan.raw_ocr_text:
                raise InsufficientDataError("Scan has no data to analyze.")
        result = AnalysisResult(
            scan_id=scan_id,
            confidence=0.0,
            action_label="pending",
        )
        self.db.add(result)
        scan.status = "analysis_pending"
        self.db.commit()
        self.db.refresh(result)
        return AnalysisRead.model_validate(result)

    def get_analysis(self, user_id: str, scan_id: str) -> AnalysisRead:
        self._get_owned(user_id, scan_id)
        result = (
            self.db.query(AnalysisResult)
            .filter(AnalysisResult.scan_id == scan_id)
            .order_by(AnalysisResult.created_at.desc())
            .first()
        )
        if not result:
            raise NotFoundError("No analysis found for this scan.")
        return AnalysisRead.model_validate(result)
