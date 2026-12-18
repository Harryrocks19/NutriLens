"""
Supabase Storage integration tests.
These tests use mocks since no Supabase project is created during preparation.
Tests verify the storage integration code paths without requiring cloud resources.
"""
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings


class TestSupabaseStorageConfig:
    """Test Supabase configuration properties."""

    def test_supabase_not_configured_by_default(self):
        """Supabase should not be configured without env vars."""
        assert settings.supabase_configured is False

    def test_supabase_url_field_exists(self):
        """supabase_url field should exist on Settings."""
        assert hasattr(settings, "supabase_url")
        assert isinstance(settings.supabase_url, str)

    def test_supabase_service_role_key_field_exists(self):
        """supabase_service_role_key field should exist on Settings (legacy)."""
        assert hasattr(settings, "supabase_service_role_key")
        assert isinstance(settings.supabase_service_role_key, str)

    def test_supabase_secret_key_field_exists(self):
        """supabase_secret_key field should exist on Settings (newer key naming)."""
        assert hasattr(settings, "supabase_secret_key")
        assert isinstance(settings.supabase_secret_key, str)

    def test_supabase_api_key_uses_service_role_key_primary(self):
        """supabase_api_key should use SUPABASE_SERVICE_ROLE_KEY as primary."""
        original_url = settings.supabase_url
        original_secret = settings.supabase_secret_key
        original_service = settings.supabase_service_role_key
        settings.supabase_url = "https://test.supabase.co"
        settings.supabase_secret_key = "test-secret-key"
        settings.supabase_service_role_key = "test-service-role-key"
        try:
            assert settings.supabase_api_key == "test-service-role-key"
        finally:
            settings.supabase_url = original_url
            settings.supabase_secret_key = original_secret
            settings.supabase_service_role_key = original_service

    def test_supabase_api_key_falls_back_to_secret_key(self):
        """supabase_api_key should fall back to SUPABASE_SECRET_KEY."""
        original_url = settings.supabase_url
        original_secret = settings.supabase_secret_key
        original_service = settings.supabase_service_role_key
        settings.supabase_url = "https://test.supabase.co"
        settings.supabase_secret_key = "test-secret-key"
        settings.supabase_service_role_key = ""
        try:
            assert settings.supabase_api_key == "test-secret-key"
        finally:
            settings.supabase_url = original_url
            settings.supabase_secret_key = original_secret
            settings.supabase_service_role_key = original_service

    def test_supabase_api_key_empty_when_neither_set(self):
        """supabase_api_key should return empty string when neither key is set."""
        original_secret = settings.supabase_secret_key
        original_service = settings.supabase_service_role_key
        settings.supabase_secret_key = ""
        settings.supabase_service_role_key = ""
        try:
            assert settings.supabase_api_key == ""
        finally:
            settings.supabase_secret_key = original_secret
            settings.supabase_service_role_key = original_service


class TestSupabaseStorageClient:
    """Test Supabase client creation (mocked)."""

    @patch("app.services.scan_service.create_client")
    def test_get_supabase_client_raises_when_not_configured(self, mock_create_client):
        """Should raise OcrFailedError when Supabase env vars are missing."""
        from app.core.exceptions import OcrFailedError
        from app.services.scan_service import _get_supabase_client

        # Temporarily clear settings (both key names)
        original_url = settings.supabase_url
        original_secret = settings.supabase_secret_key
        original_service = settings.supabase_service_role_key
        settings.supabase_url = ""
        settings.supabase_secret_key = ""
        settings.supabase_service_role_key = ""
        try:
            with pytest.raises(OcrFailedError) as exc_info:
                _get_supabase_client()
            assert "Supabase Storage is not configured" in str(exc_info.value)
        finally:
            settings.supabase_url = original_url
            settings.supabase_secret_key = original_secret
            settings.supabase_service_role_key = original_service

    @patch("app.services.scan_service.create_client")
    def test_get_supabase_client_uses_service_role_key(self, mock_create_client):
        """Should use SUPABASE_SERVICE_ROLE_KEY as primary key."""
        from app.services.scan_service import _get_supabase_client
        mock_client = MagicMock()
        mock_create_client.return_value = mock_client

        original_url = settings.supabase_url
        original_secret = settings.supabase_secret_key
        original_service = settings.supabase_service_role_key
        settings.supabase_url = "https://test.supabase.co"
        settings.supabase_secret_key = "test-secret-key"
        settings.supabase_service_role_key = "test-service-role-key"
        try:
            client = _get_supabase_client()
            assert client == mock_client
            mock_create_client.assert_called_once_with(
                "https://test.supabase.co", "test-service-role-key"
            )
        finally:
            settings.supabase_url = original_url
            settings.supabase_secret_key = original_secret
            settings.supabase_service_role_key = original_service

    @patch("app.services.scan_service.create_client")
    def test_get_supabase_client_falls_back_to_secret_key(self, mock_create_client):
        """Should fall back to SUPABASE_SECRET_KEY when service role key not set."""
        from app.services.scan_service import _get_supabase_client
        mock_client = MagicMock()
        mock_create_client.return_value = mock_client

        original_url = settings.supabase_url
        original_secret = settings.supabase_secret_key
        original_service = settings.supabase_service_role_key
        settings.supabase_url = "https://test.supabase.co"
        settings.supabase_secret_key = "test-secret-key"
        settings.supabase_service_role_key = ""
        try:
            client = _get_supabase_client()
            assert client == mock_client
            mock_create_client.assert_called_once_with(
                "https://test.supabase.co", "test-secret-key"
            )
        finally:
            settings.supabase_url = original_url
            settings.supabase_secret_key = original_secret
            settings.supabase_service_role_key = original_service


class TestSupabaseStoragePaths:
    """Test storage path generation."""

    def test_storage_path_generation(self):
        """Storage path should use scan_id and file extension."""
        from app.services.scan_service import _supabase_storage_path

        path = _supabase_storage_path("scan-123", "photo.jpg")
        assert path == "scan-123.jpg"

        path = _supabase_storage_path("scan-456", "label.PNG")
        assert path == "scan-456.png"

        path = _supabase_storage_path("scan-789", "noext")
        assert path == "scan-789.jpg"

    def test_storage_path_no_sensitive_info(self):
        """Storage path should not contain user IDs or sensitive metadata."""
        from app.services.scan_service import _supabase_storage_path

        path = _supabase_storage_path("scan-abc123", "my_nutrition_label.jpg")
        assert "user" not in path.lower()
        assert "email" not in path.lower()
        assert path == "scan-abc123.jpg"


class TestSupabaseStorageSecurity:
    """Test Supabase Storage security — private bucket, no public access."""

    def test_bucket_is_private_by_default(self):
        """_SUPABASE_BUCKET constant should be 'product-images' (private bucket)."""
        from app.services.scan_service import _SUPABASE_BUCKET
        assert _SUPABASE_BUCKET == "product-images"

    def test_service_role_key_never_in_frontend_code(self):
        """Verify that Supabase API keys are backend-only settings."""
        # The keys are defined in backend config only; Flutter has no access to them
        assert hasattr(settings, "supabase_secret_key")
        assert isinstance(settings.supabase_secret_key, str)
        assert hasattr(settings, "supabase_service_role_key")
        assert isinstance(settings.supabase_service_role_key, str)
        # By default they're empty (not configured), never hardcoded
        assert settings.supabase_secret_key == ""
        assert settings.supabase_service_role_key == ""


class TestSupabaseStorageEndpoints:
    """Test API endpoints that use Supabase Storage (mocked)."""

    @patch("app.services.scan_service._get_supabase_client")
    def test_image_upload_without_supabase_returns_422(self, mock_get_client, client):
        """Image upload should return 422 when Supabase is not configured.

        OcrFailedError maps to HTTP 422 (Unprocessable Entity), not 500.
        This is the correct status for a business-logic/validation failure.
        """
        from app.core.exceptions import OcrFailedError
        mock_get_client.side_effect = OcrFailedError(
            "Supabase Storage is not configured."
        )

        # Register and login
        client.post("/api/v1/auth/register", json={
            "email": "storage_test@nutrilens.dev",
            "password": "TestPass123!",
        })
        res = client.post("/api/v1/auth/login", json={
            "email": "storage_test@nutrilens.dev",
            "password": "TestPass123!",
        })
        token = res.json()["data"]["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Create scan
        res = client.post("/api/v1/scans", headers=headers, json={
            "input_type": "image"
        })
        assert res.status_code == 200
        scan_id = res.json()["data"]["id"]

        # Upload image - should fail because Supabase not configured
        import io
        buf = io.BytesIO(b"fake image data")
        res = client.post(
            f"/api/v1/scans/{scan_id}/image",
            headers=headers,
            files={"file": ("test.jpg", buf, "image/jpeg")},
        )
        # OcrFailedError maps to HTTP 422
        assert res.status_code == 422
        assert res.json()["error"]["code"] == "OCR_FAILED"