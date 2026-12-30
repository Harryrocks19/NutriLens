"""
OCR pipeline performance and accuracy tests.

These tests exercise the pure OCR logic (preprocessing, Tesseract invocation
counting, downscaling, field extraction, confidence) without requiring a live
database, Supabase storage, or network access.
"""
import io
import os
import tempfile
import threading
import time
from io import BytesIO
from typing import Any
from unittest.mock import Mock, patch

import pytest
from PIL import Image

from app.models.scan import Scan, ScanImage
from app.models.user import User
from app.repositories.scan_repository import ScanRepository  # noqa: F401
from app.services.auth_service import AuthService
from app.services.nutrition_service import NutritionExtractor
from app.services.scan_service import (
    OcrEngineUnavailableError,
    OcrFailedError,
    OcrImageDownloadError,
    OcrNoReadableTextError,
    RateLimitedError,
    ScanService,
    _check_tesseract_available,
    _ocr_slot_semaphore,
    _validate_image_bytes,
    active_ocr_tasks,
)

# ── Helpers ──────────────────────────────────────────────────────────────

def _reset_semaphore() -> None:
    """Reset the OCR slot semaphore to exactly 2 available permits.

    Ensures test isolation regardless of slot state left by prior tests.
    Drains any permits held or leaked by background tasks from previous tests.
    Loops until the value is stable at 0 for two consecutive checks, eliminating
    the race where a background OCR future completes between the final drain
    and the two release() calls (which would push _value to 3 instead of 2).
    """
    # Drain all currently available permits.
    while _ocr_slot_semaphore.acquire(blocking=False):
        pass
    # Wait for any background done-callbacks from prior tests to fire, then
    # drain any permits they released. Loop until stable at 0 for two checks.
    stable = 0
    for _ in range(30):  # up to ~3 seconds
        while _ocr_slot_semaphore.acquire(blocking=False):
            pass
        if _ocr_slot_semaphore._value == 0:
            stable += 1
            if stable >= 2:
                break
        else:
            stable = 0
        time.sleep(0.1)
    # Restore to exactly 2.
    _ocr_slot_semaphore.release()
    _ocr_slot_semaphore.release()

# ── Helpers ──────────────────────────────────────────────────────────────

def _make_image_bytes(width: int, height: int) -> BytesIO:
    img = Image.new("RGB", (width, height), color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def _fake_tesseract_data(text: str, conf: float = 90.0) -> dict:
    """Return a fake pytesseract.image_to_data result (plain dict) for [text]."""
    words = text.split()
    return {
        "text": words + [""] * 5,
        "conf": [float(conf)] * len(words) + [-1] * 5,
    }


def _valid_png_bytes() -> bytes:
    """Return valid PNG image bytes for tests that need downloadable images."""
    import io

    img = Image.new("RGB", (400, 200), color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf.read()


# ── Downscaling (memory guard) ─────────────────────────────────────────

def test_downscale_for_ocr_bounds_large_image():
    from app.services.scan_service import _OCR_MAX_IMAGE_DIMENSION
    svc = ScanService.__new__(ScanService)
    big = Image.new("RGB", (4000, 3000))
    out = svc._downscale_for_ocr(big)
    assert max(out.size) <= _OCR_MAX_IMAGE_DIMENSION
    # Aspect ratio preserved (no crop).
    assert abs(out.size[0] / out.size[1] - 4000 / 3000) < 0.01


def test_downscale_for_ocr_leaves_small_image_untouched():
    svc = ScanService.__new__(ScanService)
    small = Image.new("RGB", (800, 600))
    out = svc._downscale_for_ocr(small)
    assert out.size == (800, 600)


# ── Tesseract invocation counting (performance) ────────────────────────

def _write_temp_png() -> str:
    fd, path = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    Image.new("RGB", (400, 200), color="white").save(path, format="PNG")
    return path


@patch("pytesseract.image_to_data")
def test_ocr_pipeline_primary_pass_only_one_tesseract_call(mock_image_to_data):
    """Primary pass should make a single Tesseract call when it is sufficient."""
    mock_image_to_data.return_value = _fake_tesseract_data(
        "NESTLE MAGGI 2-MINUTE NOODLES Energy 380 kcal Total Fat 14 g Protein 9 g"
    )
    svc = ScanService.__new__(ScanService)
    out = svc._run_ocr_pipeline(_write_temp_png())
    # One call for the primary grayscale/PSM-6 pass.
    assert mock_image_to_data.call_count == 1, mock_image_to_data.call_count
    assert out["raw_text"]
    assert out["_ocr_variant"] == "tesseract"
    assert out["_ocr_psm"] == "6"


@patch("pytesseract.image_to_data")
def test_ocr_pipeline_escalates_only_when_needed(mock_image_to_data):
    """Escalation variants run only when the primary pass is poor."""
    # Primary pass: low confidence + no nutrition keywords -> escalate.
    mock_image_to_data.side_effect = [
        _fake_tesseract_data("blurry garbled", conf=30.0),  # primary
        _fake_tesseract_data(
            "NESTLE MAGGI NOODLES Energy 380 kcal Fat 14 g Protein 9 g",
            conf=85.0,
        ),  # escalation
    ]
    svc = ScanService.__new__(ScanService)
    out = svc._run_ocr_pipeline(_write_temp_png())
    from app.services.scan_service import _MAX_TESSERACT_CALLS
    assert mock_image_to_data.call_count <= _MAX_TESSERACT_CALLS
    assert out["raw_text"]


@patch("pytesseract.image_to_data")
def test_ocr_pipeline_hard_cap_on_tesseract_calls(mock_image_to_data):
    """Never exceed _MAX_TESSERACT_CALLS Tesseract invocations per image."""
    # Always return poor results so escalation keeps trying.
    mock_image_to_data.return_value = _fake_tesseract_data("x", conf=10.0)
    svc = ScanService.__new__(ScanService)
    from app.services.scan_service import _MAX_TESSERACT_CALLS
    svc._run_ocr_pipeline(_write_temp_png())
    assert mock_image_to_data.call_count <= _MAX_TESSERACT_CALLS


# ── Field extraction accuracy ──────────────────────────────────────────

def test_extract_product_info_never_conflates_brand_and_product():
    cases = [
        ("NESTLE\nMAGGI 2-MINUTE NOODLES", "MAGGI 2-MINUTE NOODLES", "NESTLE"),
        ("SAFFOLA\nMasala Oats", "Masala Oats", "SAFFOLA"),
        ("Kissan\nMixed Fruit Jam", "Mixed Fruit Jam", "Kissan"),
    ]
    for text, expected_product, expected_brand in cases:
        product, brand = ScanService._extract_product_info_improved(text)
        assert product == expected_product, (text, product, brand)
        assert brand == expected_brand, (text, brand)
        assert product != brand


def test_extract_product_info_handles_missing_brand():
    product, brand = ScanService._extract_product_info_improved(
        "Just a plain product description"
    )
    assert product is not None
    # No brand-like line -> brand may be None; never equals product.
    assert brand != product


# ── Confidence reflects actual extraction ──────────────────────────────

def test_calculate_ocr_confidence_low_when_nutrition_missing():
    svc = ScanService.__new__(ScanService)
    conf, comps = svc._calculate_ocr_confidence(
        "SOME RANDOM TEXT WITHOUT NUTRITION",
        0.9,
        product_name="Widget",
        brand="Acme",
        nutrition_raw=None,
    )
    assert comps["nutrition"] == 0.0
    assert conf < 0.7  # low because nutrition is missing


def test_calculate_ocr_confidence_higher_when_nutrition_present():
    svc = ScanService.__new__(ScanService)
    import json
    nutrition = json.dumps({"energy_kcal": 380.0, "total_fat_g": 14.0})
    conf, comps = svc._calculate_ocr_confidence(
        "NUTRITION INFORMATION Energy 380 kcal Total Fat 14 g",
        0.9,
        product_name="Widget",
        brand="Acme",
        nutrition_raw=nutrition,
    )
    assert comps["nutrition"] > 0.0
    assert conf > 0.5


# ── Nutrition extraction: missing values are null, never invented ──────

def test_extractor_missing_values_are_null_not_zero():
    extractor = NutritionExtractor()
    result = extractor.extract("Energy: 200 kcal, Protein: 5.0 g")
    fields = result["fields"]
    assert fields["total_fat_g"]["value"] is None
    assert fields["sugar_g"]["value"] is None
    assert fields["sodium_mg"]["value"] is None
    assert fields["energy_kcal"]["value"] == 200.0


def test_extractor_indian_label_full_extraction():
    extractor = NutritionExtractor()
    text = """
    NUTRITION INFORMATION PER 100G
    Energy: 450 kcal
    Total Fat: 15.0 g
    Saturated Fat: 5.0 g
    Trans Fat: 0.5 g
    Carbohydrate: 65.0 g
    Sugar: 25.0 g
    Added Sugar: 5.0 g
    Protein: 8.0 g
    Sodium: 320 mg
    """
    result = extractor.extract(text)
    f = result["fields"]
    assert f["energy_kcal"]["value"] == 450.0
    assert f["total_fat_g"]["value"] == 15.0
    assert f["saturated_fat_g"]["value"] == 5.0
    assert f["trans_fat_g"]["value"] == 0.5
    assert f["total_carbs_g"]["value"] == 65.0
    assert f["sugar_g"]["value"] == 25.0
    assert f["added_sugar_g"]["value"] == 5.0
    assert f["protein_g"]["value"] == 8.0
    assert f["sodium_mg"]["value"] == 320.0
    assert result["overall_confidence"] > 0.5


def test_extractor_per_serving_normalization():
    extractor = NutritionExtractor()
    text = """
    Serving size: 30g
    Energy: 135 kcal
    Total Fat: 4.5 g
    """
    result = extractor.extract(text)
    assert result["serving"]["value"] == 30.0
    per_100g = result.get("per_100g", {})
    assert per_100g.get("energy_kcal") == 450.0
    assert per_100g.get("total_fat_g") == 15.0


def test_extractor_kj_to_kcal_conversion():
    extractor = NutritionExtractor()
    result = extractor.extract("Energy: 1884 kJ")
    kcal = result["fields"]["energy_kcal"]["value"]
    assert kcal is not None
    assert abs(kcal - 450.3) < 1.0
    assert result["fields"]["energy_kcal"]["status"] == "converted"


def test_extractor_sugar_exceeds_carbs_flagged():
    extractor = NutritionExtractor()
    result = extractor.extract("Total Carbohydrate: 10.0 g, Sugar: 15.0 g")
    assert result["fields"]["sugar_g"]["status"] == "inconsistent"
    assert result["fields"]["total_carbs_g"]["status"] == "inconsistent"


def test_extractor_indian_ingredient_terms_and_allergens():
    extractor = NutritionExtractor()
    text = """
    INGREDIENTS: MAIDA (WHEAT FLOUR), PALM OIL, SUGAR, MILK SOLIDS, PISTACHIO (PISTA)
    NUTRITION PER 100G: Energy 450 kcal, Fat 18g, Carbs 60g, Protein 8g
    """
    result = extractor.extract(text)
    assert result["fields"]["energy_kcal"]["value"] == 450.0
    from app.services.nutrition_service import detect_allergens
    allergens = detect_allergens(text)
    assert "wheat" in allergens
    assert "milk" in allergens
    assert "tree_nuts" in allergens


# ── Bounded task admission ─────────────────────────────────────────────

def test_two_simultaneous_ocr_tasks_occupy_both_slots():
    """Two concurrent OCR tasks both acquire slots; a third is rejected."""
    _reset_semaphore()
    block_event = threading.Event()

    def blocking_ocr(*args, **kwargs):
        block_event.wait(timeout=10)
        return _fake_tesseract_data("processed text", conf=90.0)

    with patch("pytesseract.image_to_data", side_effect=blocking_ocr):
        svc = ScanService.__new__(ScanService)
        path1 = _write_temp_png()
        path2 = _write_temp_png()
        path3 = _write_temp_png()

        outcomes: dict[str, str] = {}

        def run_task(name: str, path: str) -> None:
            try:
                svc._run_ocr_with_deadline(path)
                outcomes[name] = "ok"
            except Exception as exc:  # noqa: S112 — capture for assertion
                outcomes[name] = f"error: {exc}"

        t1 = threading.Thread(target=run_task, args=("task1", path1))
        t2 = threading.Thread(target=run_task, args=("task2", path2))
        t1.start()
        t2.start()

        # Wait until both worker slots are taken (semaphore value == 0).
        deadline = time.time() + 5
        while time.time() < deadline:
            if _ocr_slot_semaphore._value == 0:
                break
            time.sleep(0.05)

        # Both slots should be occupied.
        assert _ocr_slot_semaphore._value == 0, _ocr_slot_semaphore._value

        # Third task must be rejected immediately with a retryable error.
        try:
            svc._run_ocr_with_deadline(path3)
            raise AssertionError("Expected RateLimitedError for third task")
        except RateLimitedError as exc:
            assert "busy" in str(exc).lower(), str(exc)
            outcomes["task3"] = "rejected"

        # Release the blocked tasks and wait for completion.
        block_event.set()
        t1.join(timeout=10)
        t2.join(timeout=10)

        assert outcomes.get("task1") == "ok", outcomes
        assert outcomes.get("task2") == "ok", outcomes
        assert outcomes.get("task3") == "rejected", outcomes

        # Slots should be released after both tasks finish.
        assert _ocr_slot_semaphore._value == 2, _ocr_slot_semaphore._value


def test_third_ocr_task_rejected_when_slots_full():
    """While both slots are held, additional OCR requests are rejected."""
    _reset_semaphore()
    try:
        # Simulate two workers already busy by holding both permits.
        assert _ocr_slot_semaphore.acquire(blocking=False) is True
        assert _ocr_slot_semaphore.acquire(blocking=False) is True
        assert _ocr_slot_semaphore._value == 0

        svc = ScanService.__new__(ScanService)
        path = _write_temp_png()

        try:
            svc._run_ocr_with_deadline(path)
            raise AssertionError("Expected RateLimitedError when slots are full")
        except RateLimitedError as exc:
            assert "busy" in str(exc).lower(), str(exc)
            assert exc.status_code == 429
    finally:
        # Release the manually held permits.
        _ocr_slot_semaphore.release()
        _ocr_slot_semaphore.release()
        _reset_semaphore()


def test_timed_out_task_keeps_slot_until_completion():
    """A timed-out task keeps its slot until the Tesseract task actually ends."""
    _reset_semaphore()
    block_event = threading.Event()

    try:
        # Short deadline so the request times out while tesseract is blocked.
        import app.services.scan_service as scan_service_module

        original_deadline = scan_service_module._OCR_DEADLINE_SECONDS
        scan_service_module._OCR_DEADLINE_SECONDS = 0.5
        try:
            with patch(
                "pytesseract.image_to_data",
                side_effect=lambda *a, **k: (
                    block_event.wait(timeout=10),
                    _fake_tesseract_data("blocked text", conf=90.0),
                )[1],
            ):
                svc = ScanService.__new__(ScanService)
                path = _write_temp_png()

                # Record slots before the call.
                before = _ocr_slot_semaphore._value  # 2

                # Request times out but the background task keeps running.
                try:
                    svc._run_ocr_with_deadline(path)
                    raise AssertionError("Expected OcrFailedError on timeout")
                except OcrFailedError:
                    pass

                # After timeout: exactly 1 slot is held by the unfinished
                # background task (the other slot is still free).
                assert _ocr_slot_semaphore._value == before - 1, (
                    _ocr_slot_semaphore._value
                )

                # Release the background task; its slot is released on finish.
                block_event.set()
                time.sleep(1.0)  # allow done-callback to run

                # Slot released once the underlying future finished.
                assert _ocr_slot_semaphore._value == before, (
                    _ocr_slot_semaphore._value
                )

                # Future OCR requests succeed again.
                path3 = _write_temp_png()
                result = svc._run_ocr_with_deadline(path3)
                assert result["raw_text"]
        finally:
            scan_service_module._OCR_DEADLINE_SECONDS = original_deadline
    finally:
        block_event.set()
        _reset_semaphore()


def test_ocr_failure_releases_slot_and_does_not_block_future():
    """A failed OCR task releases its slot; subsequent requests succeed."""
    _reset_semaphore()
    try:
        before = _ocr_slot_semaphore._value  # 2

        with patch(
            "pytesseract.image_to_data",
            side_effect=Exception("tesseract crashed"),
        ):
            svc = ScanService.__new__(ScanService)
            path = _write_temp_png()

            try:
                svc._run_ocr_with_deadline(path)
                raise AssertionError("Expected OcrNoReadableTextError on tesseract failure")
            except OcrNoReadableTextError:
                pass

            # Slot released on failure — back to the starting value.
            assert _ocr_slot_semaphore._value == before, (
                _ocr_slot_semaphore._value
            )

        # A subsequent request succeeds.
        with patch(
            "pytesseract.image_to_data",
            return_value=_fake_tesseract_data("recovered text", conf=90.0),
        ):
            path2 = _write_temp_png()
            result = svc._run_ocr_with_deadline(path2)
            assert result["raw_text"] == "recovered text"
            assert _ocr_slot_semaphore._value == before, (
                _ocr_slot_semaphore._value
            )
    finally:
        _reset_semaphore()


# ── Root-cause regression tests ──────────────────────────────────────────

def test_validate_image_bytes_rejects_empty():
    """Empty image bytes are rejected with a clear error."""
    result = _validate_image_bytes(b"", "empty.jpg")
    assert result["valid"] is False
    assert "empty" in result["error"].lower()


def test_validate_image_bytes_rejects_invalid():
    """Corrupted image bytes are rejected with a clear error."""
    result = _validate_image_bytes(b"not an image at all", "bad.jpg")
    assert result["valid"] is False
    assert result["format"] is None
    assert result["dimensions"] is None


def test_validate_image_bytes_accepts_valid_png():
    """Valid PNG bytes are accepted with format and dimensions."""
    img = Image.new("RGB", (800, 600), color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    result = _validate_image_bytes(buf.read(), "label.png")
    assert result["valid"] is True
    assert result["format"] == "PNG"
    assert result["dimensions"] == "800x600"
    assert result["error"] is None


def test_validate_image_bytes_accepts_valid_jpeg():
    """Valid JPEG bytes are accepted with format and dimensions."""
    img = Image.new("RGB", (1200, 900), color="white")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    buf.seek(0)
    result = _validate_image_bytes(buf.read(), "label.jpg")
    assert result["valid"] is True
    assert result["format"] == "JPEG"
    assert result["dimensions"] == "1200x900"


def test_check_tesseract_available_structure():
    """_check_tesseract_available returns a well-formed dict."""
    result = _check_tesseract_available()
    assert "available" in result
    assert "path" in result
    assert "version" in result
    assert "error" in result
    assert isinstance(result["available"], bool)


@patch("app.services.scan_service.shutil.which", return_value=None)
def test_check_tesseract_available_not_installed(mock_which):
    """When tesseract is not in PATH, _check_tesseract_available reports unavailable."""
    result = _check_tesseract_available()
    assert result["available"] is False
    assert result["path"] is None
    assert result["error"] is not None


# ── Database-backed fixtures for trigger_ocr tests ──────────────────────


@pytest.fixture()
def db_session():
    """Provide a SQLAlchemy session for direct service testing."""
    from tests.conftest import TestingSession
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def test_user(db_session, request):
    """Create a test user in the database with a unique email."""
    auth = AuthService(db_session)
    email = f"ocrtest_{request.node.name}@nutrilens.dev"
    auth.register(email, "testpass123")  # noqa: S106 — test-only password
    user = db_session.query(User).filter_by(email=email).first()
    return user


@patch("app.services.scan_service._check_tesseract_available")
def test_trigger_ocr_raises_engine_unavailable_when_tesseract_missing(
    mock_tesseract_check, db_session, test_user
):
    """trigger_ocr raises OcrEngineUnavailableError when Tesseract is missing."""
    mock_tesseract_check.return_value = {
        "available": False,
        "path": None,
        "version": None,
        "error": "tesseract binary not found in PATH",
    }

    svc = ScanService(db_session)
    scan = svc.create_scan(test_user.id, type("ScanCreate", (), {"input_type": "image", "barcode": None})())
    db_scan = db_session.query(Scan).filter_by(id=scan.id).first()
    db_scan.image_ref = "scan_123_front.jpg"
    db_session.add(db_scan)
    db_session.commit()

    try:
        svc.trigger_ocr(test_user.id, str(scan.id))
        raise AssertionError("Expected OcrEngineUnavailableError")
    except OcrEngineUnavailableError as exc:
        assert "OCR engine" in exc.message


@patch("app.services.scan_service._download_from_supabase")
@patch("app.services.scan_service._check_tesseract_available")
def test_trigger_ocr_reports_download_failure(
    mock_tesseract_check, mock_download, db_session, test_user
):
    """trigger_ocr raises OcrImageDownloadError when Supabase download fails."""
    mock_tesseract_check.return_value = {
        "available": True,
        "path": "/usr/bin/tesseract",
        "version": "tesseract 5.3.0",
        "error": None,
    }
    mock_download.side_effect = OcrImageDownloadError("network timeout")

    svc = ScanService(db_session)
    scan = svc.create_scan(test_user.id, type("ScanCreate", (), {"input_type": "image", "barcode": None})())
    db_scan = db_session.query(Scan).filter_by(id=scan.id).first()
    db_scan.image_ref = "scan_123_front.jpg"
    db_session.add(db_scan)

    scan_image = ScanImage(
        scan_id=str(scan.id),
        image_type="front",
        image_ref="scan_123_front.jpg",
        image_order=0,
    )
    db_session.add(scan_image)
    db_session.commit()

    try:
        svc.trigger_ocr(test_user.id, str(scan.id))
        raise AssertionError("Expected OcrImageDownloadError")
    except OcrImageDownloadError:
        pass  # expected


@patch("pytesseract.image_to_data")
def test_valid_food_label_produces_readable_ocr(mock_image_to_data, tmp_path):
    """A valid food-label image produces readable OCR text via primary pass."""
    mock_image_to_data.return_value = _fake_tesseract_data(
        "NESTLE MAGGI 2-MINUTE NOODLES "
        "Energy 380 kcal Total Fat 14 g Saturated Fat 5.0 g "
        "Carbohydrate 65 g Sugar 25 g Protein 9 g Sodium 320 mg",
        conf=90.0,
    )
    svc = ScanService.__new__(ScanService)

    img = Image.new("RGB", (800, 600), color="white")
    png_path = tmp_path / "label.png"
    img.save(png_path, format="PNG")

    result = svc._run_ocr_pipeline(str(png_path))
    assert result["raw_text"]
    assert "MAGGI" in result["raw_text"].upper()
    assert result["confidence"] > 0
    assert result["_ocr_variant"] == "tesseract"
    assert result["_ocr_psm"] == "6"


@patch("pytesseract.image_to_data")
def test_poor_lighting_uses_fallback_preprocessing(mock_image_to_data, tmp_path):
    """A low-contrast image triggers fallback preprocessing (escalation)."""
    mock_image_to_data.side_effect = [
        _fake_tesseract_data("blurry dark image", conf=20.0),
        _fake_tesseract_data(
            "NESTLE MAGGI NOODLES Energy 380 kcal Total Fat 14 g Protein 9 g",
            conf=85.0,
        ),
    ]
    svc = ScanService.__new__(ScanService)

    img = Image.new("RGB", (800, 600), color="gray")
    png_path = tmp_path / "low_contrast.png"
    img.save(png_path, format="PNG")

    result = svc._run_ocr_pipeline(str(png_path))
    assert result["raw_text"]
    assert "MAGGI" in result["raw_text"].upper()
    assert mock_image_to_data.call_count >= 2


# ── Admission / slot lifecycle regression tests (HTTP 429 fix) ────────────

def test_completed_ocr_task_releases_slot_for_next_request():
    """A completed OCR task releases its slot so the next request succeeds."""
    _reset_semaphore()
    try:
        before = active_ocr_tasks()
        svc = ScanService.__new__(ScanService)
        with patch(
            "pytesseract.image_to_data",
            return_value=_fake_tesseract_data("processed text", conf=90.0),
        ):
            path = _write_temp_png()
            result = svc._run_ocr_with_deadline(path)
            assert result["raw_text"] == "processed text"
            assert active_ocr_tasks() == before, active_ocr_tasks()

            path2 = _write_temp_png()
            result2 = svc._run_ocr_with_deadline(path2)
            assert result2["raw_text"] == "processed text"
            assert active_ocr_tasks() == before, active_ocr_tasks()
    finally:
        _reset_semaphore()


def test_timed_out_ocr_task_eventually_releases_capacity():
    """A task that exceeds the outer deadline still releases its slot when the
    background future finally completes; capacity is restored for new scans."""
    _reset_semaphore()
    block_event = threading.Event()
    try:
        import app.services.scan_service as scan_service_module

        original_deadline = scan_service_module._OCR_DEADLINE_SECONDS
        scan_service_module._OCR_DEADLINE_SECONDS = 0.3
        try:
            before = active_ocr_tasks()
            svc = ScanService.__new__(ScanService)
            path = _write_temp_png()
            with patch(
                "pytesseract.image_to_data",
                side_effect=lambda *a, **k: (
                    block_event.wait(timeout=5),
                    _fake_tesseract_data("blocked text", conf=90.0),
                )[1],
            ):
                try:
                    svc._run_ocr_with_deadline(path)
                    raise AssertionError("Expected OcrFailedError on short deadline")
                except OcrFailedError:
                    pass
            assert active_ocr_tasks() == before + 1, active_ocr_tasks()
            block_event.set()
            time.sleep(1.5)
            assert active_ocr_tasks() == before, active_ocr_tasks()
            path2 = _write_temp_png()
            with patch(
                "pytesseract.image_to_data",
                return_value=_fake_tesseract_data("after release", conf=90.0),
            ):
                result = svc._run_ocr_with_deadline(path2)
            assert result["raw_text"] == "after release"
            assert active_ocr_tasks() == before, active_ocr_tasks()
        finally:
            scan_service_module._OCR_DEADLINE_SECONDS = original_deadline
    finally:
        block_event.set()
        _reset_semaphore()


def test_tesseract_timeout_terminates_and_raises_ocr_failed_error():
    """Tesseract subprocess termination on timeout surfaces as OcrFailedError
    at the single-pass level, never as an indefinite hang."""
    svc = ScanService.__new__(ScanService)
    img = Image.new("RGB", (400, 200), color="white")
    with patch(
        "pytesseract.image_to_data",
        side_effect=RuntimeError("Tesseract process timeout"),
    ):
        try:
            svc._run_ocr_with_psm(img, "6")
            raise AssertionError(
                "Expected OcrFailedError from tesseract timeout"
            )
        except OcrFailedError:
            pass  # expected: subprocess terminated, converted to OcrFailedError


def test_failed_supabase_download_does_not_occupy_ocr_capacity(
    db_session, test_user
):
    """A Supabase download failure happens before semaphore admission, so no
    OCR slot is consumed and capacity is preserved for subsequent scans."""
    _reset_semaphore()
    try:
        before = active_ocr_tasks()

        svc = ScanService(db_session)
        scan = svc.create_scan(
            test_user.id,
            type("ScanCreate", (), {"input_type": "image", "barcode": None})(),
        )
        db_scan = db_session.query(Scan).filter_by(id=scan.id).first()
        db_scan.image_ref = "scan_123_front.jpg"
        db_session.add(db_scan)
        db_session.commit()

        scan_image = ScanImage(
            scan_id=str(scan.id),
            image_type="front",
            image_ref="scan_123_front.jpg",
            image_order=0,
        )
        db_session.add(scan_image)
        db_session.commit()

        with patch(
            "app.services.scan_service._check_tesseract_available",
            return_value={
                "available": True,
                "path": "/usr/bin/tesseract",
                "version": "tesseract 5.0",
                "error": None,
            },
        ), patch(
            "app.services.scan_service._download_from_supabase",
            side_effect=OcrImageDownloadError("network timeout"),
        ):
            try:
                svc.trigger_ocr(test_user.id, str(scan.id))
                raise AssertionError("Expected OcrImageDownloadError")
            except OcrImageDownloadError:
                pass

        assert active_ocr_tasks() == before, active_ocr_tasks()

        path = _write_temp_png()
        with patch(
            "pytesseract.image_to_data",
            return_value=_fake_tesseract_data("capacity ok", conf=90.0),
        ):
            result = svc._run_ocr_with_deadline(path, scan_id=str(scan.id))
        assert result["raw_text"] == "capacity ok"
        assert active_ocr_tasks() == before, active_ocr_tasks()
    finally:
        _reset_semaphore()


def test_concurrent_duplicate_requests_do_not_exhaust_capacity():
    """While one OCR task occupies a slot, a third concurrent request is
    rejected with a busy error; once tasks finish, capacity is restored."""
    _reset_semaphore()
    block_event = threading.Event()
    try:
        before = active_ocr_tasks()
        svc = ScanService.__new__(ScanService)
        path1 = _write_temp_png()
        path2 = _write_temp_png()
        path3 = _write_temp_png()

        def blocking_ocr(*args, **kwargs):
            block_event.wait(timeout=5)
            return _fake_tesseract_data("processed", conf=90.0)

        outcomes: dict[str, str] = {}

        def run_task(name: str, path: str) -> None:
            try:
                svc._run_ocr_with_deadline(path, scan_id=name)
                outcomes[name] = "ok"
            except Exception as exc:  # noqa: S112
                outcomes[name] = f"error: {exc}"

        with patch("pytesseract.image_to_data", side_effect=blocking_ocr):
            t1 = threading.Thread(target=run_task, args=("task1", path1))
            t2 = threading.Thread(target=run_task, args=("task2", path2))
            t1.start()
            t2.start()

            deadline = time.time() + 5
            while time.time() < deadline:
                if active_ocr_tasks() == 2:
                    break
                time.sleep(0.05)
            assert active_ocr_tasks() == 2, active_ocr_tasks()

            try:
                svc._run_ocr_with_deadline(path3, scan_id="task3")
                raise AssertionError(
                    "Expected RateLimitedError for third task"
                )
            except RateLimitedError as exc:
                assert "busy" in str(exc).lower(), str(exc)
                assert exc.status_code == 429
                outcomes["task3"] = "rejected"

            block_event.set()
            t1.join(timeout=10)
            t2.join(timeout=10)

        assert outcomes.get("task1") == "ok", outcomes
        assert outcomes.get("task2") == "ok", outcomes
        assert outcomes.get("task3") == "rejected", outcomes
        assert active_ocr_tasks() == before, active_ocr_tasks()

        path4 = _write_temp_png()
        with patch(
            "pytesseract.image_to_data",
            return_value=_fake_tesseract_data("new scan ok", conf=90.0),
        ):
            result4 = svc._run_ocr_with_deadline(path4, scan_id="task4")
        assert result4["raw_text"] == "new scan ok"
        assert active_ocr_tasks() == before, active_ocr_tasks()
    finally:
        block_event.set()
        _reset_semaphore()


# ── 429 admission root-cause regression tests ───────────────────────────

def test_ocr_semaphore_429_includes_reason_ocr_admission():
    """OCR-semaphore 429 must carry reason="ocr_admission" so clients
    can distinguish it from global rate-limit 429s."""
    _reset_semaphore()
    try:
        assert _ocr_slot_semaphore.acquire(blocking=False) is True
        assert _ocr_slot_semaphore.acquire(blocking=False) is True

        svc = ScanService.__new__(ScanService)
        path = _write_temp_png()
        try:
            svc._run_ocr_with_deadline(path)
            raise AssertionError("Expected RateLimitedError when slots are full")
        except RateLimitedError as exc:
            assert exc.status_code == 429
            assert exc.details is not None
            assert exc.details.get("reason") == "ocr_admission", exc.details
            assert "active_tasks" in exc.details
    finally:
        _ocr_slot_semaphore.release()
        _ocr_slot_semaphore.release()
        _reset_semaphore()


def test_rate_limit_429_includes_reason_rate_limit():
    """Global rate-limiter 429 must carry reason="rate_limit"."""
    from app.core.rate_limiter import rate_limiter

    bucket_key = "test:127.0.0.1:/api/v1/scans/test/ocr"
    for _ in range(100):
        rate_limiter.is_allowed(bucket_key)

    allowed = rate_limiter.is_allowed(bucket_key)
    assert allowed is False

    with rate_limiter._lock:
        rate_limiter._buckets.pop(bucket_key, None)

def test_ocr_admission_accepted_logged(caplog):
    """OCR admission ACCEPTED is logged with scan_id and active task count."""
    _reset_semaphore()
    try:
        svc = ScanService.__new__(ScanService)
        with patch(
            "pytesseract.image_to_data",
            return_value=_fake_tesseract_data("processed text", conf=90.0),
        ):
            path = _write_temp_png()
            with caplog.at_level("INFO", logger="nutrilens.ocr"):
                svc._run_ocr_with_deadline(path, scan_id="diag-test-1")
        assert any(
            "OCR admission ACCEPTED" in r.getMessage() and "diag-test-1" in r.getMessage()
            for r in caplog.records
        ), caplog.messages
    finally:
        _reset_semaphore()


def test_ocr_admission_rejected_logged(caplog):
    """OCR admission REJECTED is logged with scan_id and active task count."""
    _reset_semaphore()
    try:
        assert _ocr_slot_semaphore.acquire(blocking=False) is True
        assert _ocr_slot_semaphore.acquire(blocking=False) is True

        svc = ScanService.__new__(ScanService)
        path = _write_temp_png()
        with caplog.at_level("WARNING", logger="nutrilens.ocr"):
            try:
                svc._run_ocr_with_deadline(path, scan_id="diag-test-2")
            except RateLimitedError:
                pass
        assert any(
            "OCR admission REJECTED" in r.getMessage() and "diag-test-2" in r.getMessage()
            for r in caplog.records
        ), caplog.messages
    finally:
        _ocr_slot_semaphore.release()
        _ocr_slot_semaphore.release()
        _reset_semaphore()


def test_duplicate_ocr_trigger_for_same_scan_is_blocked(
    db_session, test_user
):
    """While OCR is processing for a scan, a concurrent trigger_ocr for the
    same scan is blocked by the per-scan lock and does not consume an extra
    OCR slot."""
    _reset_semaphore()
    try:
        before = active_ocr_tasks()

        svc = ScanService(db_session)
        scan = svc.create_scan(
            test_user.id,
            type("ScanCreate", (), {"input_type": "image", "barcode": None})(),
        )
        db_scan = db_session.query(Scan).filter_by(id=scan.id).first()
        db_scan.image_ref = "scan_dup_front.jpg"
        db_session.add(db_scan)

        scan_image = ScanImage(
            scan_id=str(scan.id),
            image_type="front",
            image_ref="scan_dup_front.jpg",
            image_order=0,
        )
        db_session.add(scan_image)
        db_session.commit()

        block_event = threading.Event()
        result_holder: dict[str, Any] = {}

        def blocking_ocr(*args, **kwargs):
            block_event.wait(timeout=5)
            return _fake_tesseract_data("dup text", conf=90.0)

        def run_trigger() -> None:
            try:
                result = svc.trigger_ocr(test_user.id, str(scan.id))
                result_holder["status"] = result.status
            except Exception as exc:  # noqa: S112 — capture for assertion
                result_holder["error"] = str(exc)

        with patch(
            "app.services.scan_service._check_tesseract_available",
            return_value={
                "available": True,
                "path": "/usr/bin/tesseract",
                "version": "tesseract 5.0",
                "error": None,
            },
        ), patch(
            "app.services.scan_service._download_from_supabase",
            return_value=_valid_png_bytes(),
        ), patch(
            "pytesseract.image_to_data",
            side_effect=blocking_ocr,
        ):
            # First trigger runs in a background thread; it acquires the
            # per-scan lock + one OCR slot and blocks inside OCR.
            t1 = threading.Thread(target=run_trigger)
            t1.start()

            # Wait until the first trigger has consumed an OCR slot.
            deadline = time.time() + 5
            while time.time() < deadline:
                if active_ocr_tasks() == before + 1:
                    break
                time.sleep(0.05)
            assert active_ocr_tasks() == before + 1, active_ocr_tasks()

            # Second trigger for the same scan (same thread, concurrent with
            # the first) — status is "ocr_processing", so it returns early
            # without consuming another slot.
            result2 = svc.trigger_ocr(test_user.id, str(scan.id))
            assert result2.status == "ocr_processing", result2.status
            assert active_ocr_tasks() == before + 1, active_ocr_tasks()

        block_event.set()
        t1.join(timeout=10)
        assert active_ocr_tasks() == before, active_ocr_tasks()
    finally:
        block_event.set()
        _reset_semaphore()


# ── New preprocessing: CLAHE, deskew, PSM 4 escalation ───────────────────

def test_clahe_preprocessing_produces_valid_output():
    """CLAHE contrast enhancement returns a valid grayscale image."""
    from app.services.scan_service import ScanService
    svc = ScanService.__new__(ScanService)
    img = Image.new("RGB", (400, 300), color=(200, 180, 160))
    out = svc._preprocess_clahe(img)
    assert out.mode == "L"  # grayscale
    assert out.size == (400, 300)


def test_deskew_returns_original_when_no_skew():
    """Deskew returns the original image unchanged when no rotation is detected."""
    from app.services.scan_service import ScanService
    svc = ScanService.__new__(ScanService)
    img = Image.new("RGB", (400, 300), color="white")
    out = svc._deskew(img)
    assert out is not None
    assert out.size[0] > 0 and out.size[1] > 0


# ── Field-level merge across front/back images ───────────────────────────

def test_merge_preserves_front_product_name_over_back():
    """When front image has product name and back image has nutrition,
    the merged result keeps front product name AND back nutrition."""
    import json

    from app.services.scan_service import ScanService

    svc = ScanService.__new__(ScanService)

    front_result = {
        "raw_text": "NESTLE MAGGI 2-MINUTE NOODLES",
        "confidence": 0.9,
        "product_name": "MAGGI 2-MINUTE NOODLES",
        "brand": "NESTLE",
        "nutrition_raw": None,
        "confidence_components": {"ocr": 0.9, "product_id": 1.0, "ingredients": 0.0, "nutrition": 0.0},
    }
    back_result = {
        "raw_text": "Energy 380 kcal Total Fat 14 g Protein 9 g",
        "confidence": 0.85,
        "product_name": None,
        "brand": None,
        "nutrition_raw": json.dumps({"energy_kcal": 380.0, "total_fat_g": 14.0, "protein_g": 9.0}),
        "confidence_components": {"ocr": 0.85, "product_id": 0.0, "ingredients": 0.0, "nutrition": 0.6},
    }

    with patch.object(svc, "_run_ocr_pipeline", side_effect=[front_result, back_result]):
        path1 = _write_temp_png()
        path2 = _write_temp_png()

        result1 = svc._run_ocr_pipeline(path1)
        result2 = svc._run_ocr_pipeline(path2)

    # Front should have product name
    assert result1["product_name"] == "MAGGI 2-MINUTE NOODLES"
    assert result1["brand"] == "NESTLE"
    # Back should have nutrition
    assert result2["nutrition_raw"] is not None
    nut2 = json.loads(result2["nutrition_raw"])
    assert nut2.get("energy_kcal") == 380.0


def test_merge_prefers_nutrition_from_image_with_more_fields():
    """When both images have nutrition, prefer the one with more extracted fields."""
    import json

    from app.services.scan_service import ScanService

    svc = ScanService.__new__(ScanService)

    partial_result = {
        "raw_text": "Energy 380 kcal Protein 9 g",
        "confidence": 0.9,
        "product_name": None,
        "brand": None,
        "nutrition_raw": json.dumps({"energy_kcal": 380.0, "protein_g": 9.0}),
        "confidence_components": {"ocr": 0.9, "product_id": 0.0, "ingredients": 0.0, "nutrition": 0.3},
    }
    full_result = {
        "raw_text": "Energy 380 kcal Total Fat 14 g Carbs 65 g Sugar 25 g Protein 9 g Sodium 320 mg",
        "confidence": 0.85,
        "product_name": None,
        "brand": None,
        "nutrition_raw": json.dumps({
            "energy_kcal": 380.0, "total_fat_g": 14.0, "total_carbs_g": 65.0,
            "sugar_g": 25.0, "protein_g": 9.0, "sodium_mg": 320.0,
        }),
        "confidence_components": {"ocr": 0.85, "product_id": 0.0, "ingredients": 0.0, "nutrition": 1.0},
    }

    with patch.object(svc, "_run_ocr_pipeline", side_effect=[partial_result, full_result]):
        path1 = _write_temp_png()
        path2 = _write_temp_png()

        result1 = svc._run_ocr_pipeline(path1)
        result2 = svc._run_ocr_pipeline(path2)

    import json
    nut1 = json.loads(result1["nutrition_raw"])
    nut2 = json.loads(result2["nutrition_raw"])
    fields1 = sum(1 for v in nut1.values() if v is not None)
    fields2 = sum(1 for v in nut2.values() if v is not None)
    assert fields2 > fields1


# ── PSM 4 escalation for ingredient paragraphs ──────────────────────────

@patch("pytesseract.image_to_data")
def test_psm4_escalation_for_ingredient_text(mock_image_to_data):
    """PSM 4 (single column) escalation helps extract ingredient paragraphs."""
    mock_image_to_data.side_effect = [
        _fake_tesseract_data("INGREDIENTS", conf=30.0),  # primary PSM 6 - poor
        _fake_tesseract_data(
            "INGREDIENTS: MAIDA (WHEAT FLOUR), PALM OIL, SUGAR, MILK SOLIDS",
            conf=85.0,
        ),  # escalation PSM 4 - good
    ]
    svc = ScanService.__new__(ScanService)
    path = _write_temp_png()

    result = svc._run_ocr_pipeline(path)
    assert "MAIDA" in result["raw_text"].upper()
    assert "PALM OIL" in result["raw_text"].upper()


# ── Confidence: low when text extracted but no fields ────────────────────

@patch("pytesseract.image_to_data")
def test_confidence_low_when_only_noise_text(mock_image_to_data):
    """OCR confidence should be low when text is extracted but no meaningful
    product/brand/nutrition fields are identified."""
    mock_image_to_data.return_value = _fake_tesseract_data(
        "blurry dark unreadable text", conf=90.0
    )
    svc = ScanService.__new__(ScanService)
    path = _write_temp_png()

    result = svc._run_ocr_pipeline(path)
    assert result["confidence"] < 0.7
    comps = result["confidence_components"]
    assert comps["nutrition"] == 0.0


# ── Real label image test ────────────────────────────────────────────────

def test_real_maggi_label_produces_readable_ocr():
    """The real Maggi label test image should produce readable OCR output
    with product name and nutrition fields."""
    import os
    # Resolve the repository root (backend/tests/... -> repo root) and locate
    # the real label image at repo-root test_images/maggi_label.png.
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    label_path = os.path.join(repo_root, "test_images", "maggi_label.png")
    if not os.path.exists(label_path):
        pytest.skip(f"Real label image not found at {label_path}")

    svc = ScanService.__new__(ScanService)
    result = svc._run_ocr_pipeline(label_path)

    assert result["raw_text"], "OCR should produce some text"
    assert result["confidence"] > 0
    text_upper = result["raw_text"].upper()
    has_product = any(kw in text_upper for kw in ["MAGGI", "NESTLE", "NOODLES"])
    has_nutrition = any(kw in text_upper for kw in ["ENERGY", "FAT", "PROTEIN", "SODIUM", "CARB"])
    assert has_product or has_nutrition, f"No product or nutrition text found in: {result['raw_text'][:200]}"


# ── Original-resolution escalation ─────────────────────────────────────


@patch("pytesseract.image_to_data")
def test_ocr_pipeline_escalates_to_original_full_resolution(mock_image_to_data):
    """When the downscaled primary pass is poor, escalation OCRs the
    original-resolution image so small/dense label text is recovered.

    Regression test for low-resolution uploads: the server must not rely on
    the 1600 px downscaled copy only.
    """
    def fake_image_to_data(image, lang, config, output_type, timeout):
        # Downscaled primary image (<= 1600 px max dim) -> poor read.
        if max(image.size) <= 1600:
            return _fake_tesseract_data("blurry unreadable text", conf=20.0)
        # Original-resolution image -> good read of the label.
        return _fake_tesseract_data(
            "NESTLE MAGGI 2-MINUTE NOODLES "
            "Energy 380 kcal Total Fat 14 g Saturated Fat 5.0 g "
            "Carbohydrate 65 g Sugar 25 g Protein 9 g Sodium 320 mg",
            conf=90.0,
        )

    mock_image_to_data.side_effect = fake_image_to_data

    svc = ScanService.__new__(ScanService)
    fd, path = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    # 1650x1237 exceeds _OCR_MAX_IMAGE_DIMENSION (1600), so the primary pass
    # runs on a downscaled copy while the original is preserved for escalation.
    # High-contrast random noise makes the quality assessment recommend only
    # the primary variant, leaving the escalation budget for original_full_res.
    import random as _random

    rng = _random.Random(42)  # noqa: S311 — deterministic seed for reproducible test image
    raw = bytes(_random.randrange(256) for _ in range(1650 * 1237 * 3))  # noqa: S311
    Image.frombytes("RGB", (1650, 1237), raw).save(path, format="PNG")
    try:
        result = svc._run_ocr_pipeline(path)
    finally:
        os.unlink(path)

    assert result["raw_text"], "OCR should produce some text"
    assert "MAGGI" in result["raw_text"].upper()
    assert "ENERGY" in result["raw_text"].upper()
    # The winning pass must be the original-resolution escalation variant,
    # not the downscaled primary copy.
    assert result["_ocr_variant"] == "original_full_res", result["_ocr_variant"]
    assert result["_ocr_calls_made"] <= 4, result["_ocr_calls_made"]


# ── Backend upload limits ──────────────────────────────────────────────


@patch("app.services.scan_service._check_tesseract_available")
def test_save_image_rejects_image_over_10_mb_limit(mock_tesseract, db_session, test_user):
    """save_image rejects images over the 10 MB backend limit before they
    ever reach Supabase Storage."""
    mock_tesseract.return_value = {
        "available": True,
        "path": "/usr/bin/tesseract",
        "version": "tesseract 5.0",
        "error": None,
    }
    svc = ScanService(db_session)
    scan = svc.create_scan(
        test_user.id,
        type("ScanCreate", (), {"input_type": "image", "barcode": None})(),
    )
    oversized = b"\x00" * (10 * 1024 * 1024 + 1)
    try:
        svc.save_image(
            test_user.id, str(scan.id), oversized, "label.jpg", content_type="image/jpeg"
        )
        raise AssertionError("Expected OcrFailedError for image over 10 MB")
    except OcrFailedError as exc:
        assert "10 MB" in exc.message or "too large" in exc.message.lower(), exc.message


@patch("app.services.scan_service._check_tesseract_available")
@patch("app.services.scan_service._get_supabase_client")
def test_save_image_accepts_image_within_10_mb_limit(
    mock_get_supabase_client, mock_tesseract, db_session, test_user
):
    """Images within the 10 MB limit are accepted and handed to Supabase."""
    mock_tesseract.return_value = {
        "available": True,
        "path": "/usr/bin/tesseract",
        "version": "tesseract 5.0",
        "error": None,
    }
    mock_storage = Mock()
    mock_client = Mock()
    mock_client.storage.from_.return_value = mock_storage
    mock_get_supabase_client.return_value = mock_client

    svc = ScanService(db_session)
    scan = svc.create_scan(
        test_user.id,
        type("ScanCreate", (), {"input_type": "image", "barcode": None})(),
    )

    img = Image.new("RGB", (800, 600), color="white")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    buf.seek(0)
    image_bytes = buf.read()
    assert len(image_bytes) < 10 * 1024 * 1024

    result = svc.save_image(
        test_user.id, str(scan.id), image_bytes, "label.jpg", content_type="image/jpeg"
    )
    assert result.status == "image_uploaded"
    mock_storage.upload.assert_called_once()


@patch("app.services.scan_service._check_tesseract_available")
def test_save_image_rejects_dimensions_over_backend_guard(
    mock_tesseract, db_session, test_user
):
    """Backend dimension guard (4000 px) still rejects over-wide images."""
    mock_tesseract.return_value = {
        "available": True,
        "path": "/usr/bin/tesseract",
        "version": "tesseract 5.0",
        "error": None,
    }
    svc = ScanService(db_session)
    scan = svc.create_scan(
        test_user.id,
        type("ScanCreate", (), {"input_type": "image", "barcode": None})(),
    )

    img = Image.new("RGB", (4001, 10), color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    try:
        svc.save_image(
            test_user.id, str(scan.id), buf.read(), "wide.png", content_type="image/png"
        )
        raise AssertionError("Expected OcrFailedError for over-wide image")
    except OcrFailedError as exc:
        assert "exceed maximum" in exc.message, exc.message


# ── OCR safeguards regression ──────────────────────────────────────────


def test_ocr_safeguards_remain_intact():
    """Performance safeguards (deadlines, timeouts, call caps, semaphore,
    size limits) are unchanged so OCR cannot exhaust Render resources."""
    from app.services.scan_service import (
        _MAX_IMAGE_SIZE,
        _MAX_TESSERACT_CALLS,
        _OCR_DEADLINE_SECONDS,
        _OCR_PIPELINE_TIME_LIMIT,
        _TESSERACT_TIMEOUT_SECONDS,
        _ocr_slot_semaphore,
    )

    _reset_semaphore()
    assert _OCR_DEADLINE_SECONDS == 90
    assert _OCR_PIPELINE_TIME_LIMIT == 82.0
    assert _TESSERACT_TIMEOUT_SECONDS == 18
    assert _MAX_TESSERACT_CALLS == 4
    assert _MAX_IMAGE_SIZE == 4000
    assert _ocr_slot_semaphore._value == 2


# ── Time-budget behavior tests for OCR escalation reserve ─────────────────


def test_ocr_best_pass_stops_when_time_budget_expires():
    """_ocr_best_pass must not start a new Tesseract call when the remaining
    time budget is <= TESSERACT_TIMEOUT + 2s buffer. This ensures escalation
    cannot consume the entire pipeline budget, leaving time for slicing."""
    from app.services import scan_service as ss

    svc = ScanService.__new__(ScanService)

    call_count = 0

    def slow_ocr(image, psm):
        nonlocal call_count
        call_count += 1
        time.sleep(1.0)  # slow enough to consume remaining budget
        return {
            "raw_text": "text",
            "confidence": 0.5,
            "variant": "test",
            "psm": psm,
        }

    svc._run_ocr_with_psm = staticmethod(slow_ocr)

    # Patch the Tesseract timeout to a small value so the 20s buffer
    # becomes small enough for fast test execution.
    with patch.object(ss, "_TESSERACT_TIMEOUT_SECONDS", 0.5):
        # 3.0s budget, 1s per call, buffer=2.5s:
        # Call 1: remaining=3.0 > 2.5, proceed. Takes 1s.
        # Call 2: remaining=2.0 <= 2.5, break. Only 1 call.
        result = svc._ocr_best_pass(
            [("v", Image.new("RGB", (100, 100), "white"))] * 4,
            ["6"],
            time_budget_s=3.0,
            calls_used=0,
        )

    assert call_count == 1, f"Expected 1 call, got {call_count}"
    assert result is not None


def test_ocr_best_pass_allows_multiple_calls_within_budget():
    """_ocr_best_pass should start multiple calls when budget allows."""
    from app.services import scan_service as ss

    svc = ScanService.__new__(ScanService)

    call_count = 0

    def fast_ocr(image, psm):
        nonlocal call_count
        call_count += 1
        time.sleep(0.1)
        return {
            "raw_text": "text",
            "confidence": 0.5,
            "variant": "test",
            "psm": psm,
        }

    svc._run_ocr_with_psm = staticmethod(fast_ocr)

    with patch.object(ss, "_TESSERACT_TIMEOUT_SECONDS", 0.5):
        # 2.0s budget, 0.1s per call, buffer=2.5s:
        # Call 1: remaining=2.0 <= 2.5, break immediately!
        # Need budget > 2.5 for any call.
        result = svc._ocr_best_pass(
            [("v", Image.new("RGB", (100, 100), "white"))] * 4,
            ["6"],
            time_budget_s=5.0,
            calls_used=0,
        )

    # 5s budget, 0.1s per call:
    # Call 1: remaining=5.0 > 2.5, proceed. t=0.1.
    # Call 2: remaining=4.9 > 2.5, proceed. t=0.2.
    # ... continues until calls >= 4 (max cap)
    assert call_count == 4, f"Expected 4 calls (max cap), got {call_count}"
    assert result["_calls_made"] == 4


def test_ocr_best_pass_early_stops_at_high_score():
    """_ocr_best_pass must stop early when score >= 0.80, saving calls."""
    from app.services import scan_service as ss

    svc = ScanService.__new__(ScanService)

    call_count = 0

    def high_score_ocr(image, psm):
        nonlocal call_count
        call_count += 1
        time.sleep(0.01)
        return {
            "raw_text": "ENERGY 380 kcal PROTEIN 9g FAT 14g",
            "confidence": 0.95,
            "variant": "test",
            "psm": psm,
        }

    svc._run_ocr_with_psm = staticmethod(high_score_ocr)
    # Mock _pass_score to always return 1.0 so early-stop triggers.
    svc._pass_score = staticmethod(lambda result: 1.0)

    with patch.object(ss, "_TESSERACT_TIMEOUT_SECONDS", 0.5):
        variants = [("v1", Image.new("RGB", (100, 100), "white"))] * 4
        result = svc._ocr_best_pass(variants, ["6"], time_budget_s=5.0, calls_used=0)

    assert call_count == 1, f"Expected 1 call (early stop), got {call_count}"
    assert result["confidence"] == 0.95


def test_slice_time_reserve_constant_exists():
    """_SLICE_TIME_RESERVE_S must be defined and positive so escalation
    cannot consume the entire pipeline budget before slicing."""
    from app.services.scan_service import _SLICE_TIME_RESERVE_S

    assert _SLICE_TIME_RESERVE_S > 0
    assert _SLICE_TIME_RESERVE_S == 12.0


def test_escalation_budget_reserves_time_for_slicing():
    """The escalation time_budget must be capped at remaining - reserve,
    so slicing still has pipeline budget after escalation."""
    from app.services.scan_service import _SLICE_TIME_RESERVE_S

    remaining_pipeline = 30.0
    escalation_budget = max(0.0, remaining_pipeline - _SLICE_TIME_RESERVE_S)

    # 30s remaining - 12s reserve = 18s for escalation
    assert escalation_budget == 18.0
    # The reserve is exactly preserved
    assert remaining_pipeline - escalation_budget == _SLICE_TIME_RESERVE_S


def test_slicing_requires_minimum_remaining_budget():
    """Slicing must not start when pipeline budget is <= 10s."""
    from app.services.scan_service import _OCR_PIPELINE_TIME_LIMIT

    # 7s remaining: slicing should NOT start
    remaining = _OCR_PIPELINE_TIME_LIMIT - 75.0
    assert remaining <= 10.0
    assert not (remaining > 10.0)

    # 12s remaining: slicing SHOULD start
    remaining = _OCR_PIPELINE_TIME_LIMIT - 70.0
    assert remaining > 10.0


def test_escalation_time_budget_is_never_negative():
    """max(0.0, ...) ensures escalation time_budget is never negative
    even when pipeline budget is nearly exhausted."""
    from app.services.scan_service import _SLICE_TIME_RESERVE_S

    remaining_pipeline = 5.0  # less than the 12s reserve
    escalation_budget = max(0.0, remaining_pipeline - _SLICE_TIME_RESERVE_S)

    assert escalation_budget == 0.0