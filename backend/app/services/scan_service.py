import io
import json
import os
import tempfile
from datetime import datetime
from typing import Any

from PIL import Image, ImageEnhance, ImageOps
from sqlalchemy import desc
from sqlalchemy.orm import Session
from supabase import Client, create_client

from app.core.config import settings
from app.core.exceptions import InsufficientDataError, NotFoundError, OcrFailedError
from app.models.analysis import AnalysisResult
from app.models.scan import Scan
from app.repositories.scan_repository import ScanRepository
from app.schemas.scan import AnalysisRead, ExtractedFieldsUpdate, ScanCreate, ScanRead
from app.services.nutrition_service import NutritionExtractor

# Supabase Storage bucket for persistent food product images (PRIVATE bucket)
# Images are NOT publicly accessible. Clients must obtain signed URLs from
# the backend to view images. The service-role key is used server-side only.
_SUPABASE_BUCKET = "product-images"

# Allowed MIME types for image upload
_ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
_MAX_IMAGE_SIZE = 4000  # max width or height in pixels

# Shared nutrition extractor instance (deterministic, stateless)
_nutrition_extractor = NutritionExtractor()


def _get_supabase_client() -> Client:
    """Create and return a Supabase client using server-side credentials.

    Uses SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY from environment.
    SUPABASE_SECRET_KEY is available for future SDK upgrades (v2.34.3+)
    but is NOT compatible with supabase-py v2.8.0 due to JWT regex
    validation in the client constructor.
    The API key is NEVER exposed to the frontend — it is only used
    on the backend for authenticated storage operations.
    """
    supabase_url = settings.supabase_url
    supabase_key = settings.supabase_api_key

    if not supabase_url or not supabase_key:
        raise OcrFailedError(
            "Supabase Storage is not configured. "
            "Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY environment variables."
        )

    return create_client(supabase_url, supabase_key)


def _supabase_storage_path(scan_id: str, filename: str) -> str:
    """Generate a storage path for an image in Supabase Storage."""
    ext = os.path.splitext(filename)[-1].lower() or ".jpg"
    return f"{scan_id}{ext}"


def _download_from_supabase(supabase: Client, storage_path: str) -> bytes:
    """Download image bytes from Supabase Storage."""
    try:
        result = supabase.storage.from_(_SUPABASE_BUCKET).download(storage_path)
        return result
    except Exception as exc:
        raise OcrFailedError(f"Failed to download image from storage: {exc}") from exc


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
        scan = self._get_owned(user_id, scan_id)
        scan_read = ScanRead.model_validate(scan)
        # Include latest analysis result
        analysis = (
            self.db.query(AnalysisResult)
            .filter(AnalysisResult.scan_id == scan_id)
            .order_by(AnalysisResult.created_at.desc())
            .first()
        )
        if analysis:
            reasons = [
                {
                    "reason_code": r.reason_code,
                    "weight": r.weight,
                    "explanation": r.explanation,
                }
                for r in analysis.reasons
            ]
            scan_read.analysis_result = AnalysisRead(
                id=str(analysis.id),
                scan_id=str(analysis.scan_id),
                methodology_version_id=str(analysis.methodology_version_id) if analysis.methodology_version_id else None,
                ingredient_score=analysis.ingredient_score,
                nutrition_score=analysis.nutrition_score,
                suitability_score=analysis.suitability_score,
                overall_score=analysis.overall_score,
                action_label=analysis.action_label,
                confidence=analysis.confidence,
                explanation=analysis.explanation,
                reasons=reasons,
            )
        return scan_read

    def list_scans(
        self,
        user_id: str,
        limit: int = 20,
        cursor: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        status: str | None = None,
    ) -> dict[str, Any]:
        """List scans with cursor-based pagination, date filter, and status filter."""
        query = self.db.query(Scan).filter(Scan.user_id == user_id)

        # Date filters
        if date_from:
            query = query.filter(Scan.created_at >= date_from)
        if date_to:
            query = query.filter(Scan.created_at <= date_to)

        # Status filter
        if status:
            query = query.filter(Scan.status == status)

        # Cursor pagination (cursor is a created_at ISO string)
        if cursor:
            try:
                cursor_dt = datetime.fromisoformat(cursor)
                query = query.filter(Scan.created_at < cursor_dt)
            except ValueError:
                pass  # Ignore invalid cursor

        # Order by created_at desc for consistent pagination
        query = query.order_by(desc(Scan.created_at))

        # Fetch one extra to detect if there's a next page
        scans = query.limit(limit + 1).all()
        has_more = len(scans) > limit
        scans = scans[:limit]

        next_cursor = None
        if has_more and scans:
            next_cursor = scans[-1].created_at.isoformat()

        return {
            "scans": [ScanRead.model_validate(s) for s in scans],
            "next_cursor": next_cursor,
            "has_more": has_more,
        }

    def delete_scan(self, user_id: str, scan_id: str) -> None:
        """Delete a scan and all its associated data (cascade)."""
        scan = self._get_owned(user_id, scan_id)
        self.db.delete(scan)
        self.db.commit()

    def save_image(self, user_id: str, scan_id: str, content: bytes, filename: str,
                   content_type: str | None = None) -> ScanRead:
        scan = self._get_owned(user_id, scan_id)

        # Validate MIME type
        if content_type and content_type not in _ALLOWED_MIME_TYPES:
            raise OcrFailedError(
                f"Unsupported image type: {content_type}. "
                f"Allowed: {', '.join(sorted(_ALLOWED_MIME_TYPES))}."
            )

        # Validate size (10 MB)
        max_bytes = 10 * 1024 * 1024
        if len(content) > max_bytes:
            raise OcrFailedError(
                f"Image too large: {len(content) / (1024 * 1024):.1f} MB. "
                f"Maximum: 10 MB."
            )

        # Validate dimensions
        try:
            img = Image.open(io.BytesIO(content))
            img.verify()
            img = Image.open(io.BytesIO(content))
            width, height = img.size
            if width > _MAX_IMAGE_SIZE or height > _MAX_IMAGE_SIZE:
                raise OcrFailedError(
                    f"Image dimensions {width}x{height} exceed maximum "
                    f"{_MAX_IMAGE_SIZE}x{_MAX_IMAGE_SIZE} pixels."
                )
        except OcrFailedError:
            raise
        except Exception as exc:
            raise OcrFailedError(f"Invalid image file: {exc}") from exc

        # Upload to Supabase Storage (private bucket)
        storage_path = _supabase_storage_path(scan_id, filename)
        try:
            supabase = _get_supabase_client()
            supabase.storage.from_(_SUPABASE_BUCKET).upload(
                storage_path,
                content,
                file_options={"content-type": content_type or "image/jpeg"},
            )
        except Exception as exc:
            raise OcrFailedError(f"Failed to upload image to storage: {exc}") from exc

        scan.image_ref = storage_path
        scan.status = "image_uploaded"
        self.db.commit()
        self.db.refresh(scan)
        return ScanRead.model_validate(scan)

    def trigger_ocr(self, user_id: str, scan_id: str) -> ScanRead:
        """
        Run real Tesseract OCR pipeline on the uploaded image.
        Falls back gracefully if Tesseract is not available.
        """
        scan = self._get_owned(user_id, scan_id)
        if not scan.image_ref and not scan.barcode:
            raise InsufficientDataError("No image or barcode to process.")

        if scan.image_ref:
            try:
                supabase = _get_supabase_client()
                image_bytes = _download_from_supabase(supabase, scan.image_ref)
            except OcrFailedError:
                raise
            except Exception as exc:
                raise OcrFailedError(f"Failed to retrieve image from storage: {exc}") from exc

            # Write to a temporary file for Tesseract OCR processing
            ext = os.path.splitext(scan.image_ref)[-1] or ".jpg"
            try:
                with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                    tmp.write(image_bytes)
                    tmp_path = tmp.name
                try:
                    ocr_result = self._run_ocr_pipeline(tmp_path)
                finally:
                    os.unlink(tmp_path)
            except OcrFailedError:
                raise
            except Exception as exc:
                raise OcrFailedError(f"OCR processing failed: {exc}") from exc

            scan.raw_ocr_text = ocr_result["raw_text"]
            scan.ocr_confidence = ocr_result["confidence"]
            scan.ocr_product_name = ocr_result.get("product_name")
            scan.ocr_brand = ocr_result.get("brand")
            scan.ocr_nutrition_raw = ocr_result.get("nutrition_raw")
            scan.status = "ocr_completed"
        else:
            scan.status = "ocr_pending"

        self.db.commit()
        self.db.refresh(scan)
        return ScanRead.model_validate(scan)

    def _run_ocr_pipeline(self, image_path: str) -> dict:
        """
        Preprocess image with Pillow, run Tesseract OCR, extract structured fields.
        Returns dict with raw_text, confidence, product_name, brand, nutrition_raw.
        """
        import pytesseract

        # Set tesseract command from config if provided
        if settings.tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd

        # 1. Load and preprocess image
        img = Image.open(image_path).convert("L")  # grayscale
        img = ImageOps.autocontrast(img)           # enhance contrast
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(1.5)

        # Resize if too small for good OCR
        width, height = img.size
        if width < 1000:
            scale = 1000 / width
            img = img.resize((int(width * scale), int(height * scale)), Image.LANCZOS)

        # 2. Run Tesseract OCR with Indian English config
        try:
            data = pytesseract.image_to_data(
                img,
                lang="eng",
                config="--psm 6",
                output_type=pytesseract.Output.DICT,
            )
        except pytesseract.TesseractNotFoundError as exc:
            raise OcrFailedError(
                "Tesseract OCR engine is not installed on this system. "
                "Install Tesseract OCR to enable label text extraction."
            ) from exc

        # 3. Extract raw text and confidence
        raw_text = pytesseract.image_to_string(img, lang="eng", config="--psm 6")
        confidences = [c for c in data["conf"] if c > 0]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
        avg_confidence = round(avg_confidence / 100.0, 3)  # convert to 0-1 scale

        # 4. Extract structured fields
        product_name, brand = self._extract_product_info(raw_text)
        nutrition_raw = self._extract_nutrition(raw_text)

        return {
            "raw_text": raw_text.strip(),
            "confidence": avg_confidence,
            "product_name": product_name,
            "brand": brand,
            "nutrition_raw": nutrition_raw,
        }

    @staticmethod
    def _extract_product_info(raw_text: str) -> tuple[str | None, str | None]:
        """Heuristically extract product name and brand from OCR text.

        Strategy:
        - Look for ALL-CAPS brand-like lines (common on Indian packaged foods)
        - First substantial line (> 3 chars) as product name candidate
        - Brand is typically shorter (2-30 chars) and appears near the top
        - Never return the same string for both name and brand
        """
        lines = [l.strip() for l in raw_text.splitlines() if l.strip()]
        if not lines:
            return None, None

        # Filter out very short noise lines (< 2 chars) but keep meaningful ones
        meaningful = [l for l in lines if len(l) >= 2]

        product_name = None
        brand = None

        # First pass: find brand-like line (short, all caps, near top)
        for i, line in enumerate(meaningful[:5]):
            if 2 <= len(line) <= 30 and line.isupper():
                brand = line
                break

        # Second pass: product name = first substantial non-brand line
        for i, line in enumerate(meaningful[:5]):
            if brand and line == brand:
                continue
            if len(line) >= 3 and len(line) <= 100:
                product_name = line
                break

        # Fallback: if no brand found, use first meaningful line as brand
        if not brand and meaningful:
            first = meaningful[0]
            if 2 <= len(first) <= 30:
                brand = first
            elif len(meaningful) > 1:
                brand = meaningful[1] if len(meaningful[1]) <= 30 else None

        # Fallback: if no product name found, use first line not used as brand
        if not product_name:
            for line in meaningful[:5]:
                if brand and line == brand:
                    continue
                if len(line) >= 3 and len(line) <= 100:
                    product_name = line
                    break

        return product_name, brand

    @staticmethod
    def _extract_nutrition(raw_text: str) -> str | None:
        """Extract structured nutrition data from OCR text using deterministic parsing.

        Returns JSON string of per-field values with confidence, or None if no
        nutrition fields found. Includes allergen detection, FSSAI number,
        veg/non-veg status, and MRP for Indian packaged foods.
        """
        if not raw_text or not raw_text.strip():
            return None
        extraction = _nutrition_extractor.extract(raw_text)
        if not extraction["fields"]:
            return None
        # Flatten to value-only dict for backward compatibility with existing code
        flat: dict[str, Any] = {}
        for key, field_info in extraction["fields"].items():
            flat[key] = field_info.get("value")
        # Include serving info
        if extraction["serving"].get("value") is not None:
            flat["serving_value"] = extraction["serving"]["value"]
            flat["serving_unit"] = extraction["serving"]["unit"]
            flat["serving_basis"] = extraction["serving"]["basis"]
        flat["overall_confidence"] = extraction["overall_confidence"]
        # Include allergen detection (flags for manual review, not confirmation)
        if extraction.get("allergens"):
            flat["allergens_detected"] = extraction["allergens"]
        # Include Indian label fields
        if extraction.get("fssai_number"):
            flat["fssai_number"] = extraction["fssai_number"]
        if extraction.get("veg_nonveg"):
            flat["veg_nonveg"] = extraction["veg_nonveg"]
        if extraction.get("mrp"):
            flat["mrp"] = extraction["mrp"]
        return json.dumps(flat) if flat else None

    def update_extracted_fields(self, user_id: str, scan_id: str,
                                data: ExtractedFieldsUpdate) -> ScanRead:
        scan = self._get_owned(user_id, scan_id)
        if data.product_name is not None:
            scan.ocr_product_name = data.product_name
        if data.brand is not None:
            scan.ocr_brand = data.brand
        if data.ingredients_raw is not None:
            scan.raw_ocr_text = data.ingredients_raw
        if data.nutrition_raw is not None:
            import json
            scan.ocr_nutrition_raw = json.dumps(data.nutrition_raw) if isinstance(data.nutrition_raw, dict) else data.nutrition_raw
        scan.status = "fields_confirmed"
        self.db.commit()
        self.db.refresh(scan)
        return ScanRead.model_validate(scan)

    def analyze(self, user_id: str, scan_id: str) -> AnalysisRead:
        """Run real scoring engine on a scan (Phase 12)."""
        from app.services.scoring_service import ScoringService
        result = ScoringService(self.db).analyze_scan(user_id, scan_id)

        return AnalysisRead(
            id=result["analysis_result_id"],
            scan_id=result["scan_id"],
            methodology_version_id=result.get("methodology_version_id"),
            ingredient_score=result["ingredient_score"],
            nutrition_score=result["nutrition_score"],
            suitability_score=result["suitability_score"],
            overall_score=result["overall_score"],
            action_label=result["action_label"],
            confidence=result["confidence"],
            reasons=result.get("reasons", []),
        )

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
