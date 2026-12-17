"""
AI Capability Assessment Tests.
Verifies which features work without Ollama and which use rule-based fallbacks.
"""
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings


class TestOllamaDisabled:
    """Verify behavior when Ollama is disabled (OLLAMA_BASE_URL empty)."""

    def test_ollama_enabled_is_false_by_default(self):
        """ollama_enabled should be False when OLLAMA_BASE_URL is empty."""
        assert settings.ollama_enabled is False

    def test_ollama_disabled_means_no_llm_calls(self):
        """When Ollama is disabled, _call_ollama should raise ValidationError immediately."""
        from app.core.exceptions import ValidationError
        from app.services.llm_service import LLMService
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        from tests.conftest import engine, TestingSession

        Session = TestingSession
        db = Session()

        try:
            service = LLMService(db)
            with pytest.raises(ValidationError) as exc_info:
                service._call_ollama("test prompt")
            assert "OLLAMA_DISABLED" in str(exc_info.value)
        finally:
            db.close()

    def test_health_check_reports_ollama_unavailable(self):
        """Health check should report ollama as unavailable but API still works."""
        client = TestClient(app)
        res = client.get("/api/v1/health")
        assert res.status_code == 200
        data = res.json()["data"]
        assert data["status"] == "ok"
        assert data["database"] == "ok"
        assert data["components"]["ollama"]["status"] in ("unavailable", "degraded")


class TestNutritionAnalysisWithoutOllama:
    """Verify nutrition analysis works without Ollama (rule-based)."""

    def test_nutrition_parser_is_rule_based(self):
        """Nutrition parsing uses deterministic regex, not Ollama."""
        from app.services.nutrition_service import NutritionParserService
        parser = NutritionParserService()
        result = parser.parse("Energy 350 kcal Total Fat 12 g Sugar 22 g Protein 8 g Sodium 450 mg")
        assert result["energy_kcal"] == 350.0
        assert result["total_fat_g"] == 12.0
        assert result["sugar_g"] == 22.0
        assert result["protein_g"] == 8.0
        assert result["sodium_mg"] == 450.0
        assert result["confidence"] > 0

    def test_scoring_thresholds_are_hardcoded(self):
        """Product scoring uses deterministic thresholds, not Ollama."""
        import app.services.scoring_service as scoring_module
        assert scoring_module._SUGAR_HIGH == 22.5
        assert scoring_module._SODIUM_HIGH == 400
        assert scoring_module._SAT_FAT_HIGH == 5.0
        assert scoring_module._FIBRE_HIGH == 6.0
        assert scoring_module._PROTEIN_HIGH == 10.0

    def test_ai_explanation_raises_when_ollama_disabled(self):
        """When Ollama is disabled, explain_score raises ValidationError (no silent fallback).

        This is an important finding: the fallback mechanism only works for transient
        Ollama failures (network errors), NOT when Ollama is disabled by configuration.
        The caller (API handler) receives a 422 error with code OLLAMA_DISABLED.
        """
        from unittest.mock import patch, mock_open
        from app.core.exceptions import ValidationError
        from app.services.llm_service import LLMService
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from app.core.database import Base
        from app.models.scan import Scan
        from app.models.analysis import AnalysisResult
        import uuid

        from tests.conftest import engine, TestingSession

        Session = TestingSession
        db = Session()
        Base.metadata.create_all(bind=engine)

        try:
            user_id = str(uuid.uuid4())
            scan = Scan(
                id=str(uuid.uuid4()),
                user_id=user_id,
                input_type="image",
                status="analyzed",
            )
            db.add(scan)
            db.flush()

            analysis = AnalysisResult(
                id=str(uuid.uuid4()),
                scan_id=scan.id,
                overall_score=75.0,
                action_label="Better Choice",
                confidence=0.8,
            )
            db.add(analysis)
            db.commit()

            service = LLMService(db)
            # Mock the prompt file read since ai/prompts/explain_score.txt doesn't exist
            with patch("builtins.open", mock_open(read_data="Explain {{product_name}} score {{overall_score}}")):
                with pytest.raises(ValidationError) as exc_info:
                    service.explain_score(user_id, scan.id)
            assert "OLLAMA_DISABLED" in str(exc_info.value)
        finally:
            db.close()


class TestDatabaseConnectivity:
    """Verify database connectivity works with configured DATABASE_URL."""

    def test_database_url_is_required(self):
        """DATABASE_URL is a required field on Settings."""
        assert hasattr(settings, "database_url")
        assert isinstance(settings.database_url, str)
        assert len(settings.database_url) > 0

    def test_connection_pooling_configured(self):
        """Database engine should have connection pooling configured."""
        from app.core.database import engine
        from sqlalchemy.pool import SingletonThreadPool

        pool = engine.pool
        assert pool is not None
        # SQLite :memory: without explicit poolclass uses SingletonThreadPool
        # PostgreSQL uses QueuePool (has size() and _overflow)
        assert isinstance(pool, SingletonThreadPool)
        # pool_pre_ping=True is set in database.py (verified by code inspection)
        assert engine.url.drivername == "sqlite"


class TestAuthentication:
    """Verify authentication works correctly."""

    def test_register_and_login_flow(self, client):
        """Full register → login → auth flow works."""
        res = client.post("/api/v1/auth/register", json={
            "email": "ai_test@nutrilens.dev",
            "password": "TestPass123!",
        })
        assert res.status_code == 200
        assert "access_token" in res.json()["data"]

        res = client.post("/api/v1/auth/login", json={
            "email": "ai_test@nutrilens.dev",
            "password": "TestPass123!",
        })
        assert res.status_code == 200
        data = res.json()["data"]
        assert data["token_type"] == "bearer"
        assert "refresh_token" in data

    def test_protected_endpoint_requires_token(self, client):
        """Endpoints requiring auth should reject missing tokens."""
        res = client.get("/api/v1/me")
        assert res.status_code == 401

    def test_wrong_password_rejected(self, client):
        """Wrong password should be rejected."""
        client.post("/api/v1/auth/register", json={
            "email": "wrong_pw@nutrilens.dev",
            "password": "TestPass123!",
        })
        res = client.post("/api/v1/auth/login", json={
            "email": "wrong_pw@nutrilens.dev",
            "password": "WrongPass!",
        })
        assert res.status_code == 401
        assert res.json()["error"]["code"] == "AUTH_INVALID"


class TestScanFunctionality:
    """Verify scan CRUD and analysis works."""

    @pytest.fixture()
    def auth_headers(self, client):
        """Register and login, return auth headers."""
        client.post("/api/v1/auth/register", json={
            "email": "scan_test@nutrilens.dev",
            "password": "TestPass123!",
        })
        res = client.post("/api/v1/auth/login", json={
            "email": "scan_test@nutrilens.dev",
            "password": "TestPass123!",
        })
        token = res.json()["data"]["access_token"]
        return {"Authorization": f"Bearer {token}"}

    def test_create_scan(self, client, auth_headers):
        """Create a scan session."""
        res = client.post("/api/v1/scans", headers=auth_headers, json={
            "input_type": "image"
        })
        assert res.status_code == 200
        data = res.json()["data"]
        assert data["status"] == "pending"
        assert "id" in data

    def test_scan_workflow_no_image(self, client, auth_headers):
        """Scan workflow without image: create → get → analyze."""
        res = client.post("/api/v1/scans", headers=auth_headers, json={
            "input_type": "image"
        })
        assert res.status_code == 200
        scan_id = res.json()["data"]["id"]

        res = client.get(f"/api/v1/scans/{scan_id}", headers=auth_headers)
        assert res.status_code == 200

        res = client.post(f"/api/v1/scans/{scan_id}/ocr", headers=auth_headers)
        assert res.status_code == 422
        assert res.json()["error"]["code"] == "INSUFFICIENT_DATA"

        res = client.post(f"/api/v1/scans/{scan_id}/analyze", headers=auth_headers)
        assert res.status_code == 200
        data = res.json()["data"]
        assert "overall_score" in data
        assert "action_label" in data
        assert data["action_label"] in ("Better Choice", "Occasional Choice", "Not a Good Match")