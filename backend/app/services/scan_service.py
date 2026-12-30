import io
import json
import logging
import os
import re
import shutil
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from datetime import datetime
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageOps
from sqlalchemy import desc
from sqlalchemy.orm import Session
from supabase import Client, create_client

from app.core.config import settings
from app.core.exceptions import (
    InsufficientDataError,
    NotFoundError,
    OcrEngineUnavailableError,
    OcrFailedError,
    OcrImageDownloadError,
    OcrInvalidImageError,
    OcrNoReadableTextError,
    RateLimitedError,
)
from app.models.analysis import AnalysisResult
from app.models.scan import Scan, ScanImage
from app.repositories.scan_repository import ScanRepository
from app.schemas.scan import AnalysisRead, ExtractedFieldsUpdate, ScanCreate, ScanRead
from app.services.nutrition_service import NutritionExtractor
from app.services.ocr_engine import (
    assess_image_quality,
    get_fallback_engine,
    get_primary_engine,
    merge_tile_results,
    preprocess_image,
    slice_image,
)

# Supabase Storage bucket for persistent food product images (PRIVATE bucket)
# Images are NOT publicly accessible. Clients must obtain signed URLs from
# the backend to view images. The service-role key is used server-side only.
_SUPABASE_BUCKET = "product-images"

# Allowed MIME types for image upload
_ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
_MAX_IMAGE_SIZE = 4000  # max width or height in pixels (upload guard)

# Shared nutrition extractor instance (deterministic, stateless)
_nutrition_extractor = NutritionExtractor()

# ── OCR performance safeguards ─────────────────────────────────────────
# Render provides limited CPU/memory. Tesseract is CPU-heavy, so we bound
# the work strictly: one efficient primary pass, at most one escalation,
# a hard processing deadline, downscaled input images, and a hard cap on
# Tesseract invocations per image.
_OCR_DEADLINE_SECONDS = 90          # hard processing deadline per scan (never raised)
_OCR_MAX_IMAGE_DIMENSION = 1600     # downscale input before OCR (bounds memory/CPU)
_OCR_PRIMARY_PSM = "6"              # single uniform block of text — best for labels
_OCR_ESCALATE_CONFIDENCE = 0.55     # below this → try an extra preprocessing variant
_OCR_ESCALATE_MIN_KEYWORDS = 2      # fewer nutrition keywords than this → escalate
_MAX_TESSERACT_CALLS = 4            # hard cap on Tesseract invocations per image

# Per-Tesseract-subprocess timeout. pytesseract 0.3.13 supports a timeout
# argument and kills the Tesseract subprocess when it expires. Passing an
# explicit (short) timeout is what makes the overall deadline actually bound
# the work instead of leaving a runaway Tesseract process in the background.
# Kept small enough that even _MAX_TESSERACT_CALLS calls fit well within the
# 90s outer deadline, so the OCR future always completes before the deadline
# and its semaphore slot is always released.
_TESSERACT_TIMEOUT_SECONDS = 18     # max wall time for a single Tesseract call
_PADDLEOCR_TIMEOUT_SECONDS = 45     # max wall time for a single PaddleOCR call

# Supabase Storage download timeout. The supabase-py download() call has no
# built-in timeout, so we enforce one ourselves to detect failed downloads
# immediately instead of waiting indefinitely.
_SUPASBASE_DOWNLOAD_TIMEOUT_SECONDS = 20  # max wall time for a storage download

# Tesseract language data required for OCR.
_OCR_LANGUAGE = "eng"

# Pipeline-level time limit. _run_ocr_pipeline must always complete before the
# 90s outer deadline in _run_ocr_with_deadline, otherwise the semaphore slot
# would be held past the deadline and could exhaust capacity. 82s leaves margin
# for the executor handoff and the done-callback release.
_OCR_PIPELINE_TIME_LIMIT = 82.0

# Time reserved after escalation so image slicing (ingredient/nutrition panels)
# still has budget to run. Slicing requires > 10s (see line ~1212) and each
# tile OCR call gets min(18s, remaining - 2s). Without this reserve, full-
# resolution escalation can consume the entire pipeline budget, leaving no
# time for slicing and risking a 90s outer deadline breach.
_SLICE_TIME_RESERVE_S = 12.0

# Bounded executor for CPU-bound OCR work (avoids thread explosion on Render).
_ocr_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="nutrilens-ocr")

# Bounded task admission: at most 2 OCR tasks can be admitted for processing
# at any time. Additional requests are rejected immediately instead of
# queueing indefinitely in the executor's unbounded internal queue.
_ocr_slot_semaphore = threading.Semaphore(2)

# Per-scan OCR locks to prevent duplicate/parallel OCR execution for the same
# scan. In-memory is a practical per-process safeguard; combined with the
# scan-status check below it prevents duplicate OCR work in the common case.
_ocr_locks: dict[str, threading.Lock] = {}
_ocr_locks_guard = threading.Lock()

logger = logging.getLogger("nutrilens.ocr")


def active_ocr_tasks() -> int:
    """Return the number of OCR worker slots currently occupied.

    Safe for diagnostics/logging. Never logs credentials or user data.
    Semaphore(2) starts with 2 available permits; occupied = 2 - available.
    """
    return 2 - _ocr_slot_semaphore._value  # type: ignore[attr-defined]


def _check_tesseract_available() -> dict[str, Any]:
    """Check whether the Tesseract executable is installed and runnable.

    Returns a dict with:
      - available: True if the tesseract binary is found in PATH
      - path: The resolved path to the tesseract binary, or None
      - version: Tesseract version string if runnable, or None
      - error: Error message if unavailable, or None
    """
    tesseract_path = shutil.which("tesseract")
    if not tesseract_path:
        return {
            "available": False,
            "path": None,
            "version": None,
            "error": "tesseract binary not found in PATH",
        }

    try:
        import subprocess

        result = subprocess.run(  # noqa: S603 — tesseract_path comes from shutil.which, not user input
            [tesseract_path, "--version"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            # First line looks like: "tesseract 5.3.0"
            version_line = result.stdout.strip().splitlines()[0]
            # Verify the English language data pack is installed. Without it
            # Tesseract runs but produces no usable output for English labels.
            langs = _list_tesseract_languages(tesseract_path)
            if _OCR_LANGUAGE not in langs:
                return {
                    "available": False,
                    "path": tesseract_path,
                    "version": version_line,
                    "error": f"Tesseract language data '{_OCR_LANGUAGE}' not installed (available: {', '.join(langs) if langs else 'none'})",
                }
            return {
                "available": True,
                "path": tesseract_path,
                "version": version_line,
                "error": None,
            }
        return {
            "available": False,
            "path": tesseract_path,
            "version": None,
            "error": f"tesseract --version exited with code {result.returncode}",
        }
    except Exception as exc:
        return {
            "available": False,
            "path": tesseract_path,
            "version": None,
            "error": f"failed to execute tesseract: {exc}",
        }


def _list_tesseract_languages(tesseract_path: str) -> list[str]:
    """Return the list of language codes Tesseract can use.

    Used to verify the English language data pack is installed before OCR.
    Never logs credentials or user data.
    """
    try:
        import subprocess  # noqa: PLC0415 — imported locally to keep module import light

        result = subprocess.run(  # noqa: S603 — path from shutil.which, not user input
            [tesseract_path, "--list-langs"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode != 0:
            return []
        lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
        # First line is a header like "List of available languages (3):"
        return lines[1:] if len(lines) > 1 else []
    except Exception:
        return []


# ── OCR diagnostics ──────────────────────────────────────────────────


class OcrDiagnostics:
    """Collects per-scan OCR diagnostic information for observability.

    Never logs authentication tokens, signed URL credentials, or private
    user information. All fields are safe to include in server logs.
    """

    def __init__(self) -> None:
        self.download_success: bool = False
        self.download_error: str | None = None
        self.downloaded_bytes: int = 0
        self.image_format: str | None = None
        self.image_dimensions: str | None = None
        self.decoding_success: bool = False
        self.decoding_error: str | None = None
        self.tesseract_available: bool = False
        self.tesseract_error: str | None = None
        self.passes_attempted: int = 0
        self.passes_succeeded: int = 0
        self.ocr_output_length: int = 0
        self.successful_pass_variant: str | None = None
        self.successful_pass_psm: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "download_success": self.download_success,
            "download_error": self.download_error,
            "downloaded_bytes": self.downloaded_bytes,
            "image_format": self.image_format,
            "image_dimensions": self.image_dimensions,
            "decoding_success": self.decoding_success,
            "decoding_error": self.decoding_error,
            "tesseract_available": self.tesseract_available,
            "tesseract_error": self.tesseract_error,
            "passes_attempted": self.passes_attempted,
            "passes_succeeded": self.passes_succeeded,
            "ocr_output_length": self.ocr_output_length,
            "successful_pass_variant": self.successful_pass_variant,
            "successful_pass_psm": self.successful_pass_psm,
        }


def _validate_image_bytes(image_bytes: bytes, filename: str) -> dict[str, Any]:
    """Validate downloaded image bytes before OCR processing.

    Returns a dict with:
      - valid: True if the image is valid and decodable
      - format: Detected image format (e.g., "JPEG", "PNG")
      - dimensions: "WxH" string, or None
      - error: Error message if invalid, or None
    """
    if not image_bytes:
        return {
            "valid": False,
            "format": None,
            "dimensions": None,
            "error": "downloaded image bytes are empty",
        }

    try:
        img = Image.open(io.BytesIO(image_bytes))
        img.verify()
        img = Image.open(io.BytesIO(image_bytes))
        return {
            "valid": True,
            "format": img.format,
            "dimensions": f"{img.size[0]}x{img.size[1]}",
            "error": None,
        }
    except Exception as exc:
        return {
            "valid": False,
            "format": None,
            "dimensions": None,
            "error": f"failed to decode image: {exc}",
        }


# Brand detection: ALL-CAPS short lines common on Indian packaging
_BRAND_PATTERNS = [
    re.compile(r"^[A-Z][A-Z0-9&'\-\.]{1,29}$"),  # SAFFOLA, NESTLE, etc.
    re.compile(r"^[A-Z][a-z]+(?:\s[A-Z][a-z]+){0,2}$"),  # Title Case Brand
]

# Product name indicators: longer lines, often with descriptive words
_PRODUCT_NAME_KEYWORDS = [
    "oats", "masala", "classic", "biscuit", "noodles", "rice", "atta",
    "dal", "sugar", "salt", "tea", "coffee", "milk", "paneer", "curd",
    "butter", "cheese", "jam", "pickle", "sauce", "oil", "ghee",
    "chips", "namkeen", "snacks", "chocolate", "powder", "flakes",
    "muesli", "cornflakes", "detergent", "soap", "shampoo",
]

# Lines that are NOT product names (marketing noise)
_NOISE_PATTERNS = [
    re.compile(r"^(MRP|Rs|₹|\d+\.?\d*\s*(rupee|rs|₹))", re.IGNORECASE),
    re.compile(r"^(net\s*wt|net\s*weight|gross\s*wt)", re.IGNORECASE),
    re.compile(r"^(manufactured|packed|marketed|imported)", re.IGNORECASE),
    re.compile(r"^(fssai|license|no\.|reg\.?)", re.IGNORECASE),
    re.compile(r"^(best\s*before|mfg|exp\s*date|expiry)", re.IGNORECASE),
    re.compile(r"^(customer\s*care|consumer\s*care|helpline)", re.IGNORECASE),
    re.compile(r"^(www\.|http|email|contact)", re.IGNORECASE),
    re.compile(r"^(ingredients|nutrition|nutrition\s*facts|nutrition\s*information)", re.IGNORECASE),
    re.compile(r"^(contains|allergen|vegetarian|non.?veg|veg\s*mark)", re.IGNORECASE),
    re.compile(r"^(store\s*in|keep\s*refrigerated|storage)", re.IGNORECASE),
    re.compile(r"^(importer|distributor|seller|seller\s*details)", re.IGNORECASE),
    re.compile(r"^(country\s*of\s*origin|origin)", re.IGNORECASE),
    re.compile(r"^(batch|lot|mfg\.?\s*date|pack\s*date)", re.IGNORECASE),
]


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
    """Download image bytes from Supabase Storage with an explicit timeout.

    The supabase-py download() call has no built-in timeout, so we run it in a
    worker thread and join with a hard deadline. A hung download is detected
    and reported immediately instead of waiting indefinitely.

    Raises OcrImageDownloadError on failure so callers can distinguish
    download failures from OCR engine failures.
    """
    result_box: dict[str, Any] = {}
    error_box: dict[str, BaseException] = {}

    def _download() -> None:
        try:
            result_box["data"] = supabase.storage.from_(_SUPABASE_BUCKET).download(
                storage_path
            )
        except BaseException as exc:  # noqa: BLE001 — capture any download failure
            error_box["error"] = exc

    thread = threading.Thread(target=_download, daemon=True, name="nutrilens-supabase-download")
    thread.start()
    thread.join(timeout=_SUPASBASE_DOWNLOAD_TIMEOUT_SECONDS)

    if thread.is_alive():
        # Daemon thread will be discarded when the process exits, but the
        # underlying HTTP request may linger. Report the timeout immediately.
        raise OcrImageDownloadError(
            f"image download from storage timed out after "
            f"{_SUPASBASE_DOWNLOAD_TIMEOUT_SECONDS}s"
        )

    if "error" in error_box:
        exc = error_box["error"]
        if isinstance(exc, OcrImageDownloadError):
            raise exc
        raise OcrImageDownloadError(
            f"failed to download image from storage: {exc}"
        ) from exc

    result = result_box.get("data")
    if not result:
        raise OcrImageDownloadError("downloaded image bytes are empty")
    return result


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
                   content_type: str | None = None, image_type: str = "front") -> ScanRead:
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
        ext = os.path.splitext(filename)[-1].lower() or ".jpg"
        storage_path = f"{scan_id}_{image_type}{ext}"
        try:
            supabase = _get_supabase_client()
            supabase.storage.from_(_SUPABASE_BUCKET).upload(
                storage_path,
                content,
                file_options={"content-type": content_type or "image/jpeg"},
            )
        except Exception as exc:
            raise OcrFailedError(f"Failed to upload image to storage: {exc}") from exc

        # Determine image order (0 for first image, increment for additional)
        existing_count = self.db.query(ScanImage).filter(
            ScanImage.scan_id == scan_id
        ).count()
        image_order = existing_count

        # Create ScanImage record
        scan_image = ScanImage(
            scan_id=scan_id,
            image_type=image_type,
            image_ref=storage_path,
            image_order=image_order,
        )
        self.db.add(scan_image)

        # Keep scan.image_ref as the primary/first image for backward compatibility
        if image_order == 0:
            scan.image_ref = storage_path

        # Update status
        if scan.status in ("pending", "image_uploaded"):
            scan.status = "image_uploaded"
        elif scan.status == "ocr_completed":
            # Re-uploading resets OCR status
            scan.status = "image_uploaded"
            scan.raw_ocr_text = None
            scan.ocr_confidence = None
            scan.ocr_product_name = None
            scan.ocr_brand = None
            scan.ocr_nutrition_raw = None

        self.db.commit()
        self.db.refresh(scan)
        return ScanRead.model_validate(scan)

    def get_scan_images(self, user_id: str, scan_id: str) -> list[dict[str, Any]]:
        """Get all images associated with a scan."""
        scan = self._get_owned(user_id, scan_id)
        images = self.db.query(ScanImage).filter(
            ScanImage.scan_id == scan_id
        ).order_by(ScanImage.image_order).all()
        return [
            {
                "id": str(img.id),
                "image_type": img.image_type,
                "image_ref": img.image_ref,
                "image_order": img.image_order,
                "created_at": img.created_at.isoformat() if img.created_at else None,
            }
            for img in images
        ]

    def _ocr_lock_for(self, scan_id: str) -> threading.Lock:
        """Return a per-scan lock used to serialise OCR execution."""
        with _ocr_locks_guard:
            lock = _ocr_locks.get(scan_id)
            if lock is None:
                lock = threading.Lock()
                _ocr_locks[scan_id] = lock
            return lock

    def _run_ocr_with_deadline(self, tmp_path: str, scan_id: str = "unknown") -> dict:
        """Run the CPU-bound OCR pipeline inside the executor with a hard deadline.

        Bounded admission: if both OCR worker slots are occupied, reject
        immediately with a retryable error instead of queueing indefinitely.

        The slot is released only when the underlying OCR future actually
        finishes or fails (via the done-callback). Because _run_ocr_pipeline is
        bounded to _OCR_PIPELINE_TIME_LIMIT (< _OCR_DEADLINE_SECONDS), the
        future always completes before the outer deadline, so slots are never
        held past the deadline and capacity is never permanently exhausted.
        """
        # Admission: try to acquire a worker slot without blocking.
        occupied_before = active_ocr_tasks()
        if not _ocr_slot_semaphore.acquire(blocking=False):
            logger.warning(
                "OCR admission REJECTED scan_id=%s active_tasks=%d (slots full)",
                scan_id, occupied_before,
            )
            raise RateLimitedError(
                "OCR server is busy. Please try again shortly.",
                details={
                    "reason": "ocr_admission",
                    "active_tasks": active_ocr_tasks(),
                },
            )

        logger.info(
            "OCR admission ACCEPTED scan_id=%s active_tasks=%d",
            scan_id, occupied_before + 1,
        )

        t0 = time.monotonic()
        try:
            future = _ocr_executor.submit(self._run_ocr_pipeline, tmp_path)
        except Exception:
            # Submit failed — release the slot we just acquired.
            _ocr_slot_semaphore.release()
            logger.warning(
                "OCR executor submit failed scan_id=%s slot_released "
                "duration_s=%.3f", scan_id, time.monotonic() - t0,
            )
            raise

        def _release_slot(fut: Any) -> None:
            duration = time.monotonic() - t0
            try:
                _ocr_slot_semaphore.release()
            except ValueError:
                # Defensive: release without matching acquire should not crash.
                pass
            logger.info(
                "OCR slot released scan_id=%s duration_s=%.3f active_tasks=%d",
                scan_id, duration, active_ocr_tasks(),
            )

        future.add_done_callback(_release_slot)

        try:
            result = future.result(timeout=_OCR_DEADLINE_SECONDS)
            duration = time.monotonic() - t0
            logger.info(
                "OCR completed scan_id=%s duration_s=%.3f active_tasks=%d",
                scan_id, duration, active_ocr_tasks(),
            )
            return result
        except FutureTimeoutError:
            duration = time.monotonic() - t0
            logger.warning(
                "OCR deadline EXCEEDED scan_id=%s duration_s=%.3f active_tasks=%d "
                "(slot will be released when background future completes)",
                scan_id, duration, active_ocr_tasks(),
            )
            raise OcrFailedError(
                f"OCR processing deadline exceeded ({_OCR_DEADLINE_SECONDS}s). "
                "Please retry or upload a smaller/clearer photo."
            )

    def trigger_ocr(self, user_id: str, scan_id: str) -> ScanRead:
        """
        Run real Tesseract OCR pipeline on all uploaded images for a scan.

        Concurrency & reliability guarantees:
        - Idempotent: if OCR already completed, return the existing result.
        - Duplicate prevention: if OCR is already in progress, report it
          instead of starting a second pass.
        - Deadline-bound: OCR is interrupted after _OCR_DEADLINE_SECONDS so a
          slow scan cannot occupy a worker indefinitely.
        - Failure-safe: uploaded images are never deleted; on OCR failure the
          scan is marked ocr_failed and the image remains in storage.
        """
        scan = self._get_owned(user_id, scan_id)
        if not scan.image_ref and not scan.barcode:
            raise InsufficientDataError("No image or barcode to process.")

        # Idempotent: OCR already completed — return the existing result.
        if scan.status == "ocr_completed":
            return ScanRead.model_validate(scan)

        # Duplicate prevention: OCR already in progress — do not start a second pass.
        if scan.status == "ocr_processing":
            return ScanRead.model_validate(scan)

        # Check Tesseract availability before doing any work.
        tesseract_check = _check_tesseract_available()
        if not tesseract_check["available"]:
            logger.error(
                "OCR engine unavailable: %s", tesseract_check["error"],
                extra={"scan_id": scan_id},
            )
            scan.status = "ocr_failed"
            self.db.commit()
            self.db.refresh(scan)
            raise OcrEngineUnavailableError(
                "OCR engine is not available on the server. "
                "Please try again later or contact support."
            )

        # Mark OCR as in progress before starting work.
        scan.status = "ocr_processing"
        scan.raw_ocr_text = None
        scan.ocr_confidence = None
        scan.ocr_product_name = None
        scan.ocr_brand = None
        scan.ocr_nutrition_raw = None
        self.db.commit()
        self.db.refresh(scan)

        # Get all images for this scan
        images = self.db.query(ScanImage).filter(
            ScanImage.scan_id == scan_id
        ).order_by(ScanImage.image_order).all()

        if not images and scan.image_ref:
            # Backward compatibility: single image in scan.image_ref
            images = [type("ScanImage", (), {
                "image_ref": scan.image_ref,
                "image_type": "front",
                "image_order": 0,
            })()]

        lock = self._ocr_lock_for(scan_id)
        acquired = lock.acquire(blocking=False)
        if not acquired:
            # Another worker/thread is already processing this scan.
            return ScanRead.model_validate(scan)

        try:
            all_raw_texts = []
            best_confidence = 0.0
            best_product_name: str | None = None
            best_brand: str | None = None
            best_nutrition_raw: str | None = None
            # Per-field confidence components merged across all images.
            # Track the best value for each component independently so that
            # e.g. front image's product_id score and back image's ingredients
            # score are both preserved instead of taking one image wholesale.
            best_confidence_components: dict[str, float] = {
                "ocr": 0.0,
                "product_id": 0.0,
                "ingredients": 0.0,
                "nutrition": 0.0,
            }
            # Track confidence of the image that supplied each field, so we
            # can prefer higher-confidence extractions instead of first-wins.
            best_product_name_conf = 0.0
            best_brand_conf = 0.0
            processed_any = False
            any_download_failure = False
            any_invalid_image = False
            any_ocr_no_text = False
            last_error: str | None = None

            for img_record in images:
                stage_timing: dict[str, float] = {}

                # --- Download image from Supabase Storage ---
                t0 = time.monotonic()
                try:
                    supabase = _get_supabase_client()
                    image_bytes = _download_from_supabase(supabase, img_record.image_ref)
                except OcrImageDownloadError as exc:
                    logger.warning(
                        "Image download failed for scan %s image %s: %s",
                        scan_id, img_record.image_ref, exc,
                    )
                    any_download_failure = True
                    last_error = str(exc)
                    continue
                except Exception as exc:  # noqa: S112 — unexpected download error
                    logger.warning(
                        "Unexpected error downloading image for scan %s: %s",
                        scan_id, exc,
                    )
                    any_download_failure = True
                    last_error = str(exc)
                    continue
                stage_timing["download_s"] = round(time.monotonic() - t0, 3)

                # --- Validate / decode image bytes ---
                t0 = time.monotonic()
                validation = _validate_image_bytes(image_bytes, img_record.image_ref)
                stage_timing["decode_s"] = round(time.monotonic() - t0, 3)
                if not validation["valid"]:
                    logger.warning(
                        "Invalid image for scan %s image %s: %s",
                        scan_id, img_record.image_ref, validation["error"],
                    )
                    any_invalid_image = True
                    last_error = validation["error"]
                    continue

                # Write to a temporary file for Tesseract OCR processing
                ext = os.path.splitext(img_record.image_ref)[-1] or ".jpg"
                tmp_path = None
                try:
                    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                        tmp.write(image_bytes)
                        tmp_path = tmp.name
                    try:
                        ocr_result = self._run_ocr_with_deadline(tmp_path, scan_id)
                    finally:
                        if tmp_path:
                            try:
                                os.unlink(tmp_path)
                            except OSError:
                                pass
                except OcrNoReadableTextError:
                    any_ocr_no_text = True
                    last_error = "OCR produced no readable text from this image."
                    continue
                except OcrFailedError as exc:
                    # Timeout or other OCR failure — log and continue to next image
                    logger.warning(
                        "OCR failed for scan %s image %s: %s",
                        scan_id, img_record.image_ref, exc,
                    )
                    last_error = str(exc)
                    continue
                except Exception as exc:  # noqa: S112 — unexpected OCR error
                    logger.warning(
                        "Unexpected OCR error for scan %s image %s: %s",
                        scan_id, img_record.image_ref, exc,
                    )
                    last_error = str(exc)
                    continue

                # Merge OCR stage timings (download, decode, tesseract) and log.
                ocr_timing = ocr_result.get("_ocr_stage_timing_s", {}) or {}
                stage_timing.update(ocr_timing)
                stage_timing["total_s"] = round(sum(stage_timing.values()), 3)
                logger.info(
                    "OCR stage timing scan_id=%s image=%s bytes=%d format=%s dims=%s "
                    "text_len=%d tesseract_duration_s=%s timing=%s",
                    scan_id,
                    img_record.image_ref,
                    len(image_bytes),
                    validation.get("format"),
                    validation.get("dimensions"),
                    ocr_result.get("_tesseract_text_len", 0),
                    ocr_result.get("_tesseract_duration_s"),
                    stage_timing,
                )

                processed_any = True
                all_raw_texts.append(f"[{img_record.image_type}]\n{ocr_result['raw_text']}")

                # Track the best confidence overall (for the scan-level confidence field).
                if ocr_result["confidence"] > best_confidence:
                    best_confidence = ocr_result["confidence"]

                # Merge per-field confidence components independently: take the
                # best value for each component across all images so that e.g.
                # front image's product_id score and back image's ingredients
                # score are both preserved.
                comps = ocr_result.get("confidence_components", {}) or {}
                for key in ("ocr", "product_id", "ingredients", "nutrition"):
                    val = comps.get(key, 0.0) or 0.0
                    if val > best_confidence_components[key]:
                        best_confidence_components[key] = val

                # --- Field-level merge across images ---
                # Prefer higher-confidence product_name/brand extraction,
                # regardless of image order. Never overwrite a good extraction
                # with a lower-confidence one from another image.
                pname = ocr_result.get("product_name")
                pconf = comps.get("product_id", 0.0) or 0.0
                if pname and (best_product_name is None or pconf > best_product_name_conf):
                    best_product_name = pname
                    best_product_name_conf = pconf

                bname = ocr_result.get("brand")
                bconf = comps.get("product_id", 0.0) or 0.0
                if bname and (best_brand is None or bconf > best_brand_conf):
                    best_brand = bname
                    best_brand_conf = bconf

                # Prefer nutrition_raw from an image that actually extracted
                # nutrition fields; fall back to any image's nutrition_raw.
                # Count fields directly from the flat JSON (no "fields" wrapper).
                if best_nutrition_raw is None:
                    best_nutrition_raw = ocr_result.get("nutrition_raw")
                elif ocr_result.get("nutrition_raw"):
                    try:
                        import json as _json

                        cur = _json.loads(best_nutrition_raw or "{}")
                        new = _json.loads(ocr_result["nutrition_raw"])
                        _nutrition_fields = (
                            "energy_kcal",
                            "total_fat_g",
                            "total_carbs_g",
                            "sugar_g",
                            "added_sugar_g",
                            "protein_g",
                            "sodium_mg",
                        )
                        cur_fields = sum(
                            1 for f in _nutrition_fields if cur.get(f) is not None
                        )
                        new_fields = sum(
                            1 for f in _nutrition_fields if new.get(f) is not None
                        )
                        if new_fields > cur_fields:
                            best_nutrition_raw = ocr_result["nutrition_raw"]
                    except (json.JSONDecodeError, TypeError):
                        pass

            # --- Determine final outcome ---
            if not processed_any or not all_raw_texts:
                # No image could be processed at all. Distinguish the cause.
                if any_download_failure:
                    scan.status = "ocr_failed"
                    self.db.commit()
                    self.db.refresh(scan)
                    raise OcrImageDownloadError(
                        last_error or "Failed to download image(s) from storage."
                    )
                if any_invalid_image:
                    scan.status = "ocr_failed"
                    self.db.commit()
                    self.db.refresh(scan)
                    raise OcrInvalidImageError(
                        last_error or "One or more images could not be decoded."
                    )
                if any_ocr_no_text:
                    scan.status = "ocr_failed"
                    self.db.commit()
                    self.db.refresh(scan)
                    raise OcrNoReadableTextError(
                        "OCR completed but no readable text was found in any image. "
                        "Please upload a clearer photo of the product label."
                    )
                # Generic fallback
                scan.status = "ocr_failed"
                self.db.commit()
                self.db.refresh(scan)
                raise OcrFailedError(
                    last_error or "OCR produced no readable text from any image."
                )

            # Combine raw texts from all images (front first, then back).
            combined_raw_text = "\n\n".join(all_raw_texts)

            scan.raw_ocr_text = combined_raw_text
            scan.ocr_confidence = best_confidence
            scan.ocr_confidence_components = json.dumps(best_confidence_components)
            scan.ocr_product_name = best_product_name
            scan.ocr_brand = best_brand
            scan.ocr_nutrition_raw = best_nutrition_raw
            scan.status = "ocr_completed"

            self.db.commit()
            self.db.refresh(scan)
            return ScanRead.model_validate(scan)
        finally:
            lock.release()

    def _run_ocr_pipeline(self, image_path: str) -> dict:
        """
        Run a resource-conscious OCR pipeline on a single image.

        Strategy (designed for Render's limited CPU/memory):
        1. Downscale large images to bound memory/CPU before any OCR work.
        2. Primary pass: one preprocessing variant (grayscale + autocontrast)
           with a single Tesseract call (image_to_data returns both text and
           per-word confidence in one invocation). PSM 6 suits packaged labels.
        3. Escalation only when needed: if the primary pass is low-confidence
           or lacks nutrition keywords, try at most one additional variant /
           PSM combination.
        4. Hard cap on total Tesseract invocations (_MAX_TESSERACT_CALLS).

        Returns dict with raw_text, confidence, product_name, brand, nutrition_raw.
        """
        import time as _time

        import pytesseract

        # Set tesseract command from config if provided
        if settings.tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd

        stage_timing: dict[str, float] = {}

        # 1. Load image, correct EXIF orientation, and downscale to bound
        #    memory/CPU. EXIF transpose rotates camera photos that carry an
        #    orientation tag so the label is upright for OCR.
        #
        # The ORIGINAL image (before downscaling) is preserved as
        # original_image so that high-resolution slicing can operate on
        # full-resolution pixel data when needed. The downscaled pil_image
        # is used for normal full-image OCR to keep CPU/memory bounded.
        t0 = _time.monotonic()
        try:
            pil_image = Image.open(image_path)
        except Exception as exc:
            raise OcrFailedError(f"Failed to open image: {exc}") from exc
        try:
            pil_image = ImageOps.exif_transpose(pil_image)
        except Exception:
            # EXIF correction is best-effort; proceed with the image as-is.
            pass

        # Protect against extremely large images that would exhaust memory.
        # Cap total pixels at ~4MP (e.g. 2000x2000) for the original image.
        # Larger images are downscaled proportionally before any further use.
        original_image = pil_image
        max_pixels = 4_000_000  # ~4 megapixels
        try:
            ow, oh = original_image.size
            if ow * oh > max_pixels:
                scale = (max_pixels / float(ow * oh)) ** 0.5
                original_image = original_image.resize(
                    (max(1, int(ow * scale)), max(1, int(oh * scale))),
                    Image.LANCZOS,
                )
        except Exception:
            # If we can't read dimensions, proceed with the image as-is.
            pass

        pil_image = self._downscale_for_ocr(pil_image)
        stage_timing["load_and_prepare_s"] = round(_time.monotonic() - t0, 3)

        # Pipeline-level clock: enforce _OCR_PIPELINE_TIME_LIMIT so the future
        # always completes before the 90s outer deadline and its semaphore
        # slot is always released.
        pipeline_t0 = _time.monotonic()

        def _enforce_pipeline_deadline() -> None:
            """Raise OcrFailedError if the pipeline time budget is exhausted."""
            elapsed = _time.monotonic() - pipeline_t0
            if elapsed >= _OCR_PIPELINE_TIME_LIMIT:
                raise OcrFailedError(
                    f"OCR pipeline time limit exceeded "
                    f"({_OCR_PIPELINE_TIME_LIMIT:.0f}s). "
                    "Please retry or upload a smaller/clearer photo."
                )

        def _remaining_pipeline_budget_s() -> float:
            return _OCR_PIPELINE_TIME_LIMIT - (_time.monotonic() - pipeline_t0)

        # Assess image quality to select preprocessing variants selectively.
        quality = assess_image_quality(pil_image)
        recommended_variants = quality["recommended_variants"]

        # Build primary variant from quality assessment.
        primary_variants = [("grayscale_autocontrast", preprocess_image(pil_image, "primary"))]

        # Escalation variants: original full-resolution FIRST. Full resolution
        # is essential for recovering small/dense text (ingredients, nutrition
        # tables) that is lost when downscaled to 1600px for the primary pass.
        # Preprocessing variants of the downscaled image cannot recover detail
        # that was already discarded by the downscale, so original_full_res
        # must be tried before any preprocessing variant. It is added first so
        # that within the tight _MAX_TESSERACT_CALLS budget (typically 3 calls
        # remaining after the primary pass), full-resolution OCR gets a chance
        # before calls are exhausted on variants of the downscaled image.
        escalation_variants = []
        if original_image.size != pil_image.size:
            escalation_variants.append(("original_full_res", original_image))
        # Then preprocessing variants recommended by quality assessment.
        for variant in recommended_variants:
            if variant == "primary":
                continue
            escalation_variants.append((variant, preprocess_image(pil_image, variant)))
        # Finally deskew as best-effort rotation correction.
        if ("deskew", preprocess_image(pil_image, "deskew")) not in escalation_variants:
            escalation_variants.append(("deskew", preprocess_image(pil_image, "deskew")))

        # 2. Primary pass — single variant, single PSM, single Tesseract call.
        # Respect the pipeline time budget so the future completes before the
        # outer deadline and the semaphore slot is always released.
        t0 = _time.monotonic()
        tesseract_engine = get_primary_engine()
        primary_img = primary_variants[0][1] if primary_variants else pil_image
        try:
            best_result = tesseract_engine.run(
                primary_img,
                psm=_OCR_PRIMARY_PSM,
                timeout_s=_TESSERACT_TIMEOUT_SECONDS,
            )
        except OcrFailedError:
            best_result = None
        # Normalize engine result to dict format used downstream.
        if best_result is not None:
            best_result = {
                "raw_text": best_result.raw_text,
                "confidence": best_result.confidence,
                "variant": best_result.variant,
                "psm": best_result.psm,
                "_calls_made": best_result.calls_made,
                "_duration_s": best_result.duration_s,
                "engine": best_result.engine,
            }
        stage_timing["primary_ocr_s"] = round(_time.monotonic() - t0, 3)
        _enforce_pipeline_deadline()

        # 3. Escalate only when necessary (low confidence or missing nutrition keywords).
        # Only escalate if enough time remains for at least one more Tesseract
        # call; otherwise the overall deadline would be at risk.
        needs_escalation = (
            not best_result
            or not best_result.get("raw_text")
            or best_result["confidence"] < _OCR_ESCALATE_CONFIDENCE
            or self._nutrition_keyword_count(best_result.get("raw_text", ""))
            < _OCR_ESCALATE_MIN_KEYWORDS
        )
        if needs_escalation:
            if _remaining_pipeline_budget_s() <= _TESSERACT_TIMEOUT_SECONDS + 2.0:
                # Not enough time for another (potentially slow) Tesseract call.
                # Return the primary result rather than risking the deadline.
                stage_timing["escalation_ocr_s"] = 0.0
                stage_timing["escalation_skipped_deadline"] = True
            else:
                t0 = _time.monotonic()
                # Escalation tries multiple preprocessing variants with two PSM
                # modes: PSM 6 (single uniform block, good for front labels) and
                # PSM 4 (single column of text, better for ingredient paragraphs
                # on back-side labels). Total Tesseract calls remain bounded by
                # _MAX_TESSERACT_CALLS and early-stop at score >= 0.80.
                primary_calls = best_result.get("_calls_made", 0) if best_result else 0
                escalated = self._ocr_best_pass(
                    escalation_variants, [_OCR_PRIMARY_PSM, "4"],
                    # Reserve time for slicing so escalation cannot consume the
                    # entire pipeline budget. Slicing needs > 10s to run and is
                    # the only path that recovers small/dense text from
                    # ingredient and nutrition panels on full-resolution tiles.
                    time_budget_s=max(0.0, _remaining_pipeline_budget_s() - _SLICE_TIME_RESERVE_S),
                    calls_used=primary_calls,
                )
                stage_timing["escalation_ocr_s"] = round(_time.monotonic() - t0, 3)
                if escalated and self._pass_score(escalated) > self._pass_score(best_result):
                    best_result = escalated

        # 3b. PaddleOCR fallback: if Tesseract primary+escalation produced poor
        # results and PaddleOCR is available, try it as a fallback engine.
        # PaddleOCR often handles small/dense printed text better than Tesseract.
        needs_paddle_fallback = (
            best_result is not None
            and best_result.get("raw_text")
            and (
                best_result["confidence"] < _OCR_ESCALATE_CONFIDENCE
                or self._nutrition_keyword_count(best_result.get("raw_text", ""))
                < _OCR_ESCALATE_MIN_KEYWORDS
            )
        )
        paddle_engine = get_fallback_engine()
        if needs_paddle_fallback and paddle_engine is not None:
            if _remaining_pipeline_budget_s() > _PADDLEOCR_TIMEOUT_SECONDS + 2.0:
                t0 = _time.monotonic()
                try:
                    paddle_result = paddle_engine.run(pil_image)
                    paddle_result_dict = {
                        "raw_text": paddle_result.raw_text,
                        "confidence": paddle_result.confidence,
                        "variant": paddle_result.variant,
                        "psm": paddle_result.psm,
                        "_calls_made": paddle_result.calls_made,
                        "_duration_s": paddle_result.duration_s,
                        "engine": paddle_result.engine,
                    }
                    stage_timing["paddleocr_fallback_s"] = round(
                        _time.monotonic() - t0, 3
                    )
                    if self._pass_score(paddle_result_dict) > self._pass_score(best_result or {}):
                        best_result = paddle_result_dict
                except (OcrEngineUnavailableError, OcrFailedError) as exc:
                    stage_timing["paddleocr_fallback_s"] = 0.0
                    stage_timing["paddleocr_fallback_error"] = str(exc)
            else:
                stage_timing["paddleocr_skipped_deadline"] = True

        # 3c. Image slicing fallback: if both Tesseract and PaddleOCR produced
        # poor results, slice the image into overlapping tiles and OCR each tile
        # individually. This helps recover small/dense text (ingredients, nutrition
        # tables) that may be too small when the full image is downscaled.
        needs_slicing = (
            best_result is not None
            and (
                not best_result.get("raw_text")
                or best_result["confidence"] < _OCR_ESCALATE_CONFIDENCE
                or self._nutrition_keyword_count(best_result.get("raw_text", ""))
                < _OCR_ESCALATE_MIN_KEYWORDS
            )
        )
        if needs_slicing and _remaining_pipeline_budget_s() > 10.0:
            t0 = _time.monotonic()
            try:
                # Slice from the ORIGINAL (full-resolution) image so that
                # small/dense text is not lost to the 1600px downscale.
                tiles = slice_image(original_image)
                if tiles:
                    tile_results = []
                    tesseract_engine = get_primary_engine()
                    for tile in tiles:
                        tile_psm = "6" if tile.tile_index == 0 else "4"
                        try:
                            tr = tesseract_engine.run(
                                tile.image,
                                psm=tile_psm,
                                timeout_s=min(_TESSERACT_TIMEOUT_SECONDS, _remaining_pipeline_budget_s() - 2.0),
                            )
                            tile_results.append((tile, tr))
                        except OcrFailedError:
                            continue
                    if tile_results:
                        sliced = merge_tile_results(tile_results, original_image.size[0], original_image.size[1])
                        sliced_dict = {
                            "raw_text": sliced.raw_text,
                            "confidence": sliced.confidence,
                            "variant": sliced.variant,
                            "psm": sliced.psm,
                            "_calls_made": sliced.calls_made,
                            "_duration_s": sliced.duration_s,
                            "engine": sliced.engine,
                            "tiles_processed": sliced.tiles_processed,
                        }
                        stage_timing["slice_ocr_s"] = round(_time.monotonic() - t0, 3)
                        if self._pass_score(sliced_dict) > self._pass_score(best_result or {}):
                            best_result = sliced_dict
                    else:
                        stage_timing["slice_ocr_s"] = 0.0
                else:
                    stage_timing["slice_ocr_s"] = 0.0
            except Exception as exc:
                stage_timing["slice_ocr_s"] = 0.0
                stage_timing["slice_error"] = str(exc)
        elif needs_slicing:
            stage_timing["slice_skipped_deadline"] = True

        if not best_result or not best_result.get("raw_text"):
            raise OcrNoReadableTextError("OCR produced no readable text from the image.")

        raw_text = best_result["raw_text"].strip()
        tesseract_conf = best_result["confidence"]

        # 4. Extract structured fields from the best result.
        product_name, brand = self._extract_product_info_improved(raw_text)
        nutrition_raw = self._extract_nutrition(raw_text)

        # 5. Calculate quality-based confidence (reflects actual extraction).
        confidence, confidence_components = self._calculate_ocr_confidence(
            raw_text, tesseract_conf, product_name, brand, nutrition_raw
        )

        total_ocr_s = round(
            stage_timing.get("primary_ocr_s", 0)
            + stage_timing.get("escalation_ocr_s", 0)
            + stage_timing.get("paddleocr_fallback_s", 0)
            + stage_timing.get("slice_ocr_s", 0),
            3,
        )
        return {
            "raw_text": raw_text,
            "confidence": confidence,
            "confidence_components": confidence_components,
            "product_name": product_name,
            "brand": brand,
            "nutrition_raw": nutrition_raw,
            "_ocr_variant": best_result["variant"],
            "_ocr_psm": best_result["psm"],
            "_ocr_engine": best_result.get("engine", "tesseract"),
            "_ocr_calls_made": best_result.get("_calls_made", 0),
            "_ocr_tiles_processed": best_result.get("tiles_processed", 0),
            "_ocr_stage_timing_s": stage_timing,
            "_ocr_total_ocr_s": total_ocr_s,
            "_ocr_text_len": len(raw_text),
        }

    @staticmethod
    def _downscale_for_ocr(pil_image: Image.Image) -> Image.Image:
        """Downscale images whose max dimension exceeds _OCR_MAX_IMAGE_DIMENSION.

        Preserves aspect ratio and never crops — nutrition labels need the full
        frame. Returns a new image; the original is left untouched.
        """
        try:
            width, height = pil_image.size
        except Exception:
            return pil_image
        if max(width, height) <= _OCR_MAX_IMAGE_DIMENSION:
            return pil_image
        scale = _OCR_MAX_IMAGE_DIMENSION / float(max(width, height))
        new_size = (max(1, int(width * scale)), max(1, int(height * scale)))
        return pil_image.resize(new_size, Image.LANCZOS)

    @staticmethod
    def _preprocess_primary(pil_image: Image.Image) -> Image.Image:
        """Efficient primary preprocessing: grayscale + autocontrast."""
        return ImageOps.autocontrast(pil_image.convert("L"))

    @staticmethod
    def _preprocess_otsu(pil_image: Image.Image) -> Image.Image:
        """Escalation preprocessing: Otsu binarisation."""
        cv_img = cv2.cvtColor(np.array(pil_image.convert("RGB")), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        return Image.fromarray(thresh)

    @staticmethod
    def _preprocess_adaptive(pil_image: Image.Image) -> Image.Image:
        """Escalation preprocessing: adaptive Gaussian threshold."""
        cv_img = cv2.cvtColor(np.array(pil_image.convert("RGB")), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
        adaptive = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
        )
        return Image.fromarray(adaptive)

    @staticmethod
    def _preprocess_clahe(pil_image: Image.Image) -> Image.Image:
        """CLAHE contrast enhancement for small, low-contrast printed text.

        CLAHE (Contrast Limited Adaptive Histogram Equalization) improves
        readability of small ingredient text without destroying fine strokes,
        unlike global OTSU binarisation which can obliterate thin characters.
        """
        cv_img = cv2.cvtColor(np.array(pil_image.convert("RGB")), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        return Image.fromarray(enhanced)

    @staticmethod
    def _preprocess_sharpen(pil_image: Image.Image) -> Image.Image:
        """Light unsharp masking to recover fine text detail.

        Applied only to grayscale images; keeps enhancement mild so noise
        is not amplified into OCR errors.
        """
        cv_img = cv2.cvtColor(np.array(pil_image.convert("RGB")), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (0, 0), 3)
        sharpened = cv2.addWeighted(gray, 1.5, blurred, -0.5, 0)
        return Image.fromarray(sharpened)

    @staticmethod
    def _deskew(pil_image: Image.Image) -> Image.Image:
        """Correct slight rotation (±15 degrees) from handheld phone photos.

        Rotated labels cause Tesseract to merge/split lines, reducing
        accuracy for product names and nutrition tables. Uses Hough-line
        angle estimation and rotates the canvas to straighten text lines.
        Returns the original image if no clear skew is detected.
        """
        try:
            cv_img = cv2.cvtColor(np.array(pil_image.convert("RGB")), cv2.COLOR_RGB2BGR)
            gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
            gray = cv2.medianBlur(gray, 3)
            edges = cv2.Canny(gray, 50, 150, apertureSize=3)
            lines = cv2.HoughLinesP(
                edges, 1, np.pi / 180, threshold=100, minLineLength=100, maxLineGap=10
            )
            if lines is None or len(lines) == 0:
                return pil_image
            angles = []
            for line in lines[:50]:
                x1, y1, x2, y2 = line[0]
                angle = np.degrees(np.arctan2(y2 - y1, x2 - x1))
                # Only consider near-horizontal lines (skew candidates)
                if -45 < angle < 45:
                    angles.append(angle)
            if not angles:
                return pil_image
            median_angle = float(np.median(angles))
            if abs(median_angle) < 0.5:
                return pil_image
            # Clamp to reasonable range
            median_angle = max(-15.0, min(15.0, median_angle))
            (h, w) = gray.shape[:2]
            center = (w // 2, h // 2)
            M = cv2.getRotationMatrix2D(center, median_angle, 1.0)
            rotated = cv2.warpAffine(
                gray, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
            )
            return Image.fromarray(rotated)
        except Exception:
            # Deskew is best-effort; proceed with the image as-is.
            return pil_image

    def _ocr_best_pass(
        self,
        variants: list[tuple[str, Image.Image]],
        psm_modes: list[str],
        time_budget_s: float | None = None,
        calls_used: int = 0,
    ) -> dict | None:
        """Run OCR over variant/PSM combinations and return the best-scoring result.

        Stops at the first qualifying pass (high confidence) to save CPU, and
        never exceeds _MAX_TESSERACT_CALLS total Tesseract invocations.
        Respects time_budget_s: stops attempting new passes when the pipeline
        time budget is exhausted so the overall OCR future completes before
        the outer deadline and its semaphore slot is always released.
        """
        best_result: dict | None = None
        best_score = -1.0
        calls = calls_used
        pass_start = time.monotonic()

        for variant_name, variant_img in variants:
            for psm in psm_modes:
                if calls >= _MAX_TESSERACT_CALLS:
                    break
                # Honor the pipeline time budget: do not start another
                # (potentially slow) Tesseract call if no time remains.
                if time_budget_s is not None:
                    elapsed = time.monotonic() - pass_start
                    remaining = time_budget_s - elapsed
                    if remaining <= _TESSERACT_TIMEOUT_SECONDS + 2.0:
                        break
                calls += 1
                try:
                    result = self._run_ocr_with_psm(variant_img, psm)
                except Exception:  # noqa: S112 — intentional: skip failed pass
                    continue

                score = self._pass_score(result)
                if score > best_score:
                    best_score = score
                    best_result = {
                        "raw_text": result["raw_text"],
                        "confidence": result["confidence"],
                        "variant": variant_name,
                        "psm": psm,
                    }

                # High-quality result is good enough — stop early.
                if best_score >= 0.80:
                    best_result["_calls_made"] = calls
                    return best_result
            if calls >= _MAX_TESSERACT_CALLS:
                break

        if best_result is not None:
            best_result["_calls_made"] = calls
        return best_result

    @staticmethod
    def _pass_score(result: dict) -> float:
        """Score a single OCR pass result (text + Tesseract confidence).

        Safely handles empty/missing results (e.g. when best_result is None
        because no pass has produced readable text yet).
        """
        if not result or not result.get("raw_text"):
            return 0.0
        return ScanService._score_ocr_result(result["raw_text"], result.get("confidence", 0.0))

    @staticmethod
    def _nutrition_keyword_count(text: str) -> int:
        """Count nutrition-label keywords present in OCR text."""
        if not text:
            return 0
        text_lower = text.lower()
        keywords = [
            "energy", "protein", "fat", "carbohydrate", "sugar", "sodium",
            "fibre", "fiber", "nutrition", "ingredients", "mrp", "net wt",
            "serving", "per 100g", "per 100ml",
        ]
        return sum(1 for kw in keywords if kw in text_lower)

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

    @staticmethod
    def _run_ocr_with_psm(image: Image.Image, psm: str) -> dict:
        """Run Tesseract OCR with a specific PSM mode.

        Uses image_to_data (single invocation) which returns both the
        recognised text and per-word confidences — avoids the previous
        double invocation (image_to_data + image_to_string).

        A hard subprocess timeout is passed to pytesseract. When it expires,
        pytesseract terminates/kills the Tesseract subprocess and raises
        RuntimeError, so a slow or hung OCR call can never block forever.
        """
        import time as _time

        import pytesseract

        if settings.tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
        config = f"--psm {psm}"
        start = _time.monotonic()
        try:
            data = pytesseract.image_to_data(
                image,
                lang=_OCR_LANGUAGE,
                config=config,
                output_type=pytesseract.Output.DICT,
                timeout=_TESSERACT_TIMEOUT_SECONDS,
            )
        except RuntimeError as exc:
            # pytesseract raises RuntimeError('Tesseract process timeout') when
            # the Tesseract subprocess is killed due to the timeout above.
            elapsed = _time.monotonic() - start
            logger.warning(
                "Tesseract OCR subprocess killed after %.1fs (psm=%s): %s",
                elapsed,
                psm,
                exc,
            )
            raise OcrFailedError(
                f"Tesseract OCR exceeded {_TESSERACT_TIMEOUT_SECONDS}s timeout"
            ) from exc
        except Exception as exc:  # noqa: S112 — treat any Tesseract error as a failed pass
            elapsed = _time.monotonic() - start
            logger.warning(
                "Tesseract OCR error after %.1fs (psm=%s): %s", elapsed, psm, exc
            )
            raise OcrFailedError(f"Tesseract OCR failed: {exc}") from exc
        elapsed = _time.monotonic() - start
        # Reconstruct text preserving line structure: group words by their
        # vertical position (top) so product/brand line-based extraction works.
        # Binning tops within a small tolerance treats words on the same line
        # together even if their top values differ by a pixel or two.
        line_groups: dict[int, list[tuple[int, str]]] = {}
        confidences = [c for c in data.get("conf", []) if c > 0]
        for idx, word in enumerate(data.get("text", [])):
            if not word or not word.strip():
                continue
            try:
                top = int(data.get("top", [0])[idx])
                left = int(data.get("left", [0])[idx])
            except (IndexError, ValueError):
                top, left = 0, 0
            bin_top = (top // 6) * 6
            line_groups.setdefault(bin_top, []).append((left, word.strip()))
        # Order lines top-to-bottom; within a line, words left-to-right.
        lines_out = []
        for bin_top in sorted(line_groups.keys()):
            words_in_line = [w for _, w in sorted(line_groups[bin_top], key=lambda p: p[0])]
            lines_out.append(" ".join(words_in_line))
        raw_text = "\n".join(lines_out).strip()
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
        logger.debug(
            "Tesseract pass psm=%s duration=%.1fs text_len=%d lines=%d avg_conf=%.2f",
            psm,
            elapsed,
            len(raw_text),
            len(lines_out),
            avg_confidence / 100.0,
        )
        return {
            "raw_text": raw_text,
            "confidence": round(avg_confidence / 100.0, 3),
            "_tesseract_duration_s": round(elapsed, 3),
            "_tesseract_text_len": len(raw_text),
        }

    @staticmethod
    def _score_ocr_result(raw_text: str, confidence: float) -> float:
        """Score an OCR result based on text quality for nutrition label extraction."""
        if not raw_text or not raw_text.strip():
            return 0.0
        lines = [l.strip() for l in raw_text.splitlines() if l.strip()]
        if not lines:
            return 0.0
        score = confidence * 0.4
        char_count = len(raw_text.replace(" ", ""))
        score += min(char_count / 500.0, 0.3) * 0.3
        text_lower = raw_text.lower()
        nutrition_keywords = [
            "energy", "protein", "fat", "carbohydrate", "sugar", "sodium",
            "fibre", "fiber", "nutrition", "ingredients", "mrp", "net wt",
            "serving", "per 100g", "per 100ml",
        ]
        keyword_count = sum(1 for kw in nutrition_keywords if kw in text_lower)
        score += min(keyword_count / len(nutrition_keywords), 1.0) * 0.2
        product_like = 0
        for line in lines:
            if (line.isupper() and 3 <= len(line) <= 30) or \
               (line[0].isupper() and len(line) >= 5 and len(line) <= 60):
                product_like += 1
        score += min(product_like / 5.0, 1.0) * 0.1
        return round(min(score, 1.0), 3)

    @staticmethod
    def _is_noise_line(line: str) -> bool:
        """Check if a line is marketing noise, not a product name."""
        return any(pattern.match(line) for pattern in _NOISE_PATTERNS)

    @staticmethod
    def _extract_product_info_improved(raw_text: str) -> tuple[str | None, str | None]:
        """Improved extraction of product name and brand from OCR text."""
        lines = [l.strip() for l in raw_text.splitlines() if l.strip()]
        if not lines:
            return None, None
        meaningful = [l for l in lines if len(l) >= 2 and not ScanService._is_noise_line(l)]
        if not meaningful:
            return None, None
        product_name: str | None = None
        brand: str | None = None
        for i, line in enumerate(meaningful[:8]):
            if 2 <= len(line) <= 30:
                is_all_caps = line.isupper() and any(c.isalpha() for c in line)
                matches_brand_pattern = any(p.match(line) for p in _BRAND_PATTERNS)
                if (is_all_caps or matches_brand_pattern) and not ScanService._is_noise_line(line):
                    brand = line
                    break
        for i, line in enumerate(meaningful[:8]):
            if brand and line == brand:
                continue
            if len(line) < 3 or len(line) > 100:
                continue
            if ScanService._is_noise_line(line):
                continue
            line_lower = line.lower()
            has_product_keyword = any(kw in line_lower for kw in _PRODUCT_NAME_KEYWORDS)
            if has_product_keyword or (not line.isupper() and len(line) >= 5):
                product_name = line
                break
        if not product_name:
            for line in meaningful[:8]:
                if brand and line == brand:
                    continue
                if len(line) >= 3 and len(line) <= 100 and not ScanService._is_noise_line(line):
                    product_name = line
                    break
        if not brand:
            for line in meaningful[:8]:
                if 2 <= len(line) <= 30 and not ScanService._is_noise_line(line):
                    brand = line
                    break
        return product_name, brand

    @staticmethod
    def _calculate_ocr_confidence(
        raw_text: str,
        tesseract_confidence: float,
        product_name: str | None,
        brand: str | None,
        nutrition_raw: str | None,
    ) -> tuple[float, dict[str, float]]:
        """Calculate OCR confidence based on actual extraction quality.

        Returns (overall_confidence, component_scores) where component_scores
        breaks down confidence into:
          - ocr: Tesseract character-level confidence
          - product_id: product name + brand extraction quality
          - ingredients: ingredients text presence quality
          - nutrition: nutrition table extraction quality
        """
        ocr_conf = tesseract_confidence

        # Product identification confidence
        product_id_conf = 0.0
        if product_name and len(product_name) >= 3:
            product_id_conf += 0.6
        if brand and len(brand) >= 2 and brand != product_name:
            product_id_conf += 0.4
        product_id_conf = round(min(product_id_conf, 1.0), 3)

        # Ingredients extraction confidence
        ingredients_conf = 0.0
        if raw_text:
            text_lower = raw_text.lower()
            if "ingredient" in text_lower or "contents" in text_lower:
                ingredients_conf = 0.7
            if "ingredient" in text_lower:
                ingredients_conf = 0.9
        ingredients_conf = round(min(ingredients_conf, 1.0), 3)

        # Nutrition extraction confidence
        nutrition_conf = 0.0
        if nutrition_raw:
            try:
                import json
                data = json.loads(nutrition_raw)
                nutrition_fields = [
                    "energy_kcal", "total_fat_g", "total_carbs_g",
                    "sugar_g", "protein_g", "sodium_mg",
                ]
                found = sum(1 for f in nutrition_fields if data.get(f) is not None)
                nutrition_conf = round(found / len(nutrition_fields), 3)
            except (json.JSONDecodeError, TypeError):
                nutrition_conf = 0.3  # Has raw text but not parseable
        nutrition_conf = round(min(nutrition_conf, 1.0), 3)

        # Overall: weighted combination
        overall = (
            ocr_conf * 0.25
            + product_id_conf * 0.25
            + ingredients_conf * 0.25
            + nutrition_conf * 0.25
        )
        overall = round(min(overall, 1.0), 3)

        return overall, {
            "ocr": round(ocr_conf, 3),
            "product_id": product_id_conf,
            "ingredients": ingredients_conf,
            "nutrition": nutrition_conf,
        }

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
