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
from unittest.mock import patch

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
    """
    # Drain all currently available permits.
    while _ocr_slot_semaphore.acquire(blocking=False):
        pass
    # Give leaked background threads from prior tests a moment to release
    # permits, then drain those too.
    time.sleep(0.3)
    while _ocr_slot_semaphore.acquire(blocking=False):
        pass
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
    assert out["_ocr_variant"] == "grayscale_autocontrast"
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
    assert result["_ocr_variant"] == "grayscale_autocontrast"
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
