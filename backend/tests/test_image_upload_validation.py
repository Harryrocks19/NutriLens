"""
Tests for image upload size validation and 413 handling.
"""
import io
import os
from unittest.mock import MagicMock, patch

import pytest
from fastapi import status
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db
from app.main import app

TEST_DB_URL = "sqlite:///./test_upload_validation.db"


def override_get_db(TestingSession):
    def _override():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()
    return _override


@pytest.fixture()
def db_client():
    if os.path.exists("./test_upload_validation.db"):
        os.remove("./test_upload_validation.db")
    engine = create_engine(
        TEST_DB_URL,
        connect_args={"check_same_thread": False},
        poolclass=__import__("sqlalchemy.pool", fromlist=["StaticPool"]).StaticPool,
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    app.dependency_overrides[get_db] = override_get_db(TestingSession)
    client = TestClient(app, raise_server_exceptions=False)
    yield client
    app.dependency_overrides.clear()
    engine.dispose()
    if os.path.exists("./test_upload_validation.db"):
        os.remove("./test_upload_validation.db")


def _register_and_login(client, email="upload@nutrilens.dev"):
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "TestPass123!"},
    )
    assert res.status_code == 200, f"Register failed: {res.status_code} {res.text}"
    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "TestPass123!"},
    )
    assert res.status_code == 200, f"Login failed: {res.status_code} {res.text}"
    token = res.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create_scan(client, headers):
    res = client.post(
        "/api/v1/scans",
        headers=headers,
        json={"input_type": "image"},
    )
    assert res.status_code == 200, f"Create scan failed: {res.status_code} {res.text}"
    return res.json()["data"]["id"]


def _make_jpeg_bytes(width=100, height=100, quality=85):
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color=(255, 0, 0))
    img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def _mock_supabase_upload():
    """Mock Supabase storage client to avoid real network calls in tests."""
    mock_client = MagicMock()
    mock_storage = MagicMock()
    mock_bucket = MagicMock()
    mock_bucket.upload.return_value = None
    mock_storage.from_.return_value = mock_bucket
    mock_client.storage.return_value = mock_storage
    return mock_client


class TestImageUploadValidation:
    def test_small_image_upload_succeeds(self, db_client):
        headers = _register_and_login(db_client)
        scan_id = _create_scan(db_client, headers)
        image_bytes = _make_jpeg_bytes(100, 100)

        with patch(
            "app.services.scan_service._get_supabase_client",
            return_value=_mock_supabase_upload(),
        ):
            res = db_client.post(
                f"/api/v1/scans/{scan_id}/image",
                headers=headers,
                files={"file": ("label.jpg", image_bytes, "image/jpeg")},
            )
        assert res.status_code == 200, f"Upload failed: {res.status_code} {res.text}"
        assert res.json()["data"]["status"] == "image_uploaded"

    def test_oversized_image_returns_413(self, db_client):
        headers = _register_and_login(db_client)
        scan_id = _create_scan(db_client, headers)
        # Create content > 10 MB using random bytes
        large_content = b"x" * (10 * 1024 * 1024 + 1)
        assert len(large_content) > 10 * 1024 * 1024

        res = db_client.post(
            f"/api/v1/scans/{scan_id}/image",
            headers=headers,
            files={"file": ("label.jpg", large_content, "image/jpeg")},
        )
        assert res.status_code == status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, (
            f"Expected 413, got {res.status_code}: {res.text}"
        )
        body = res.json()
        assert body["error"]["code"] == "PAYLOAD_TOO_LARGE"
        assert "too large" in body["error"]["message"].lower()

    def test_invalid_image_rejected(self, db_client):
        headers = _register_and_login(db_client)
        scan_id = _create_scan(db_client, headers)

        res = db_client.post(
            f"/api/v1/scans/{scan_id}/image",
            headers=headers,
            files={"file": ("label.txt", b"not an image", "text/plain")},
        )
        # Should fail with client error (not 500)
        assert res.status_code in (400, 413, 422), (
            f"Expected client error, got {res.status_code}: {res.text}"
        )

    def test_png_image_upload_succeeds(self, db_client):
        headers = _register_and_login(db_client)
        scan_id = _create_scan(db_client, headers)
        buf = io.BytesIO()
        img = Image.new("RGB", (200, 200), color=(0, 255, 0))
        img.save(buf, format="PNG")
        png_bytes = buf.getvalue()

        with patch(
            "app.services.scan_service._get_supabase_client",
            return_value=_mock_supabase_upload(),
        ):
            res = db_client.post(
                f"/api/v1/scans/{scan_id}/image",
                headers=headers,
                files={"file": ("label.png", png_bytes, "image/png")},
            )
        assert res.status_code == 200, f"Upload failed: {res.status_code} {res.text}"
        assert res.json()["data"]["status"] == "image_uploaded"

    def test_confirm_fields_with_string_nutrition_raw_succeeds(self, db_client):
        """Regression: nutrition_raw as JSON string (from GET response) must be accepted.

        Previously the schema required dict | None, causing 422 when Flutter
        echoed back the string stored in the database.
        """
        headers = _register_and_login(db_client)
        scan_id = _create_scan(db_client, headers)

        # Upload image first (mocked supabase)
        with patch(
            "app.services.scan_service._get_supabase_client",
            return_value=_mock_supabase_upload(),
        ):
            res = db_client.post(
                f"/api/v1/scans/{scan_id}/image",
                headers=headers,
                files={"file": ("label.jpg", _make_jpeg_bytes(), "image/jpeg")},
            )
        assert res.status_code == 200

        # Confirm with nutrition_raw as a JSON STRING (what Flutter sends)
        res = db_client.patch(
            f"/api/v1/scans/{scan_id}/extracted-fields",
            headers=headers,
            json={
                "product_name": "Test Product",
                "brand": "Test Brand",
                "ingredients_raw": "oats, sugar, salt",
                "nutrition_raw": '{"energy": 350, "protein": 10}',
            },
        )
        assert res.status_code == 200, (
            f"Confirm with string nutrition_raw failed: {res.status_code} {res.text}"
        )
        data = res.json()["data"]
        assert data["ocr_product_name"] == "Test Product"
        assert data["ocr_brand"] == "Test Brand"

    def test_confirm_fields_with_dict_nutrition_raw_succeeds(self, db_client):
        """nutrition_raw as a dict must also be accepted."""
        headers = _register_and_login(db_client)
        scan_id = _create_scan(db_client, headers)

        res = db_client.patch(
            f"/api/v1/scans/{scan_id}/extracted-fields",
            headers=headers,
            json={
                "product_name": "Test Product",
                "brand": "Test Brand",
                "ingredients_raw": "oats, sugar, salt",
                "nutrition_raw": {"energy": 350, "protein": 10},
            },
        )
        assert res.status_code == 200, (
            f"Confirm with dict nutrition_raw failed: {res.status_code} {res.text}"
        )

    def test_confirm_fields_empty_optional_ingredients(self, db_client):
        """Empty ingredients_raw (optional field) must not cause validation failure."""
        headers = _register_and_login(db_client)
        scan_id = _create_scan(db_client, headers)

        res = db_client.patch(
            f"/api/v1/scans/{scan_id}/extracted-fields",
            headers=headers,
            json={
                "product_name": "Test Product",
                "brand": "Test Brand",
                "ingredients_raw": "",
                "nutrition_raw": None,
            },
        )
        assert res.status_code == 200, (
            f"Confirm with empty ingredients failed: {res.status_code} {res.text}"
        )

    def test_confirm_fields_malformed_payload_returns_422(self, db_client):
        """Malformed payload (wrong type for product_name) returns 422 with field detail."""
        headers = _register_and_login(db_client)
        scan_id = _create_scan(db_client, headers)

        res = db_client.patch(
            f"/api/v1/scans/{scan_id}/extracted-fields",
            headers=headers,
            json={
                "product_name": 12345,  # wrong type — should be str
            },
        )
        assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY, (
            f"Expected 422 for malformed payload, got {res.status_code}: {res.text}"
        )
        body = res.json()
        assert body["error"]["code"] == "VALIDATION_ERROR"
        assert "product_name" in str(body["error"].get("details", ""))
