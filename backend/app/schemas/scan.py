from typing import Any

from pydantic import BaseModel, Field


class AnalysisRead(BaseModel):
    id: str
    scan_id: str
    methodology_version_id: str | None = None
    ingredient_score: float | None
    nutrition_score: float | None
    suitability_score: float | None
    overall_score: float | None
    action_label: str | None
    confidence: float | None
    explanation: str | None = None
    reasons: list[dict[str, Any]] = []
    model_config = {"from_attributes": True}


class ScanCreate(BaseModel):
    input_type: str = Field(pattern="^(barcode|image|both)$")
    barcode: str | None = None


class ScanRead(BaseModel):
    id: str
    input_type: str
    barcode: str | None
    status: str
    ocr_confidence: float | None
    ocr_confidence_components: str | None = None  # JSON
    product_id: str | None
    ocr_product_name: str | None = None
    ocr_brand: str | None = None
    ocr_nutrition_raw: str | None = None
    analysis_result: AnalysisRead | None = None
    model_config = {"from_attributes": True}


class ExtractedFieldsUpdate(BaseModel):
    product_name: str | None = None
    brand: str | None = None
    ingredients_raw: str | None = None
    nutrition_raw: str | dict | None = None
