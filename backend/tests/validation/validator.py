"""Validation pipeline for comparing extraction results against ground truth.

Loads test cases, runs nutrition extraction, and compares against manually
verified reference values. Produces accuracy metrics and a validation report.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.services.nutrition_service import NutritionExtractor

from .dataset import NUTRITION_FIELDS, TestCase, ValidationDataset

NUMERICAL_TOLERANCE_PCT = 5.0

# Tesseract OCR command path (auto-detected or set manually)
TESSERACT_CMD = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def ocr_from_image(image_path: str | Path) -> dict[str, Any]:
    """Run Tesseract OCR on a packaged-food label image.

    Preprocesses the image (grayscale, contrast enhancement, resize) then
    runs Tesseract OCR -- same pipeline used by scan_service.py.

    Returns a dict with:
        raw_text: str — full OCR output
        confidence: float — average OCR confidence (0.0 to 1.0)
    """
    import pytesseract
    from PIL import Image, ImageEnhance, ImageOps

    image_path = Path(image_path)
    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")

    # Set tesseract command path
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD

    # Load and preprocess image (same pipeline as scan_service.py)
    img = Image.open(image_path).convert("L")  # grayscale
    img = ImageOps.autocontrast(img)  # enhance contrast
    enhancer = ImageEnhance.Contrast(img)
    img = enhancer.enhance(1.5)

    # Resize if too small for good OCR
    width, height = img.size
    if width < 1000:
        scale = 1000 / width
        img = img.resize((int(width * scale), int(height * scale)), Image.LANCZOS)

    # Run Tesseract OCR
    try:
        data = pytesseract.image_to_data(
            img, lang="eng", config="--psm 6",
            output_type=pytesseract.Output.DICT,
        )
    except pytesseract.TesseractNotFoundError as exc:
        raise RuntimeError(
            "Tesseract OCR engine not found. Install Tesseract OCR and ensure "
            "tesseract.exe is at C:\\Program Files\\Tesseract-OCR\\tesseract.exe "
            "or update TESSERACT_CMD in validator.py."
        ) from exc

    # Extract raw text and confidence
    raw_text = pytesseract.image_to_string(img, lang="eng", config="--psm 6")
    confidences = [c for c in data["conf"] if c > 0]
    avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
    avg_confidence = round(avg_confidence / 100.0, 3)  # convert to 0-1 scale

    return {
        "raw_text": raw_text.strip(),
        "confidence": avg_confidence,
    }


@dataclass
class FieldValidationResult:
    """Result of validating a single nutrition field."""

    field_name: str
    expected: float | None
    extracted: float | None
    match: bool
    error_pct: float | None
    status: str  # "correct", "missing", "incorrect", "both_missing"


@dataclass
class CaseValidationResult:
    """Result of validating a single test case."""

    product_id: str
    product_name: str
    category: str
    image_is_real: bool
    fields: list[FieldValidationResult]
    overall_confidence: float
    correct_count: int
    missing_count: int
    incorrect_count: int
    both_missing_count: int
    total_fields: int
    field_accuracy_pct: float
    numerical_errors: dict[str, float]
    validation_status: str
    notes: list[str] = field(default_factory=list)


@dataclass
class ValidationReport:
    """Aggregated validation report across all test cases."""

    dataset_name: str
    total_cases: int
    real_image_cases: int
    synthetic_cases: int
    case_results: list[CaseValidationResult]
    total_fields_tested: int
    total_correct: int
    total_missing: int
    total_incorrect: int
    total_both_missing: int
    overall_field_accuracy_pct: float
    category_metrics: dict[str, Any] = field(default_factory=dict)
    field_metrics: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "dataset_name": self.dataset_name,
            "total_cases": self.total_cases,
            "real_image_cases": self.real_image_cases,
            "synthetic_cases": self.synthetic_cases,
            "total_fields_tested": self.total_fields_tested,
            "total_correct": self.total_correct,
            "total_missing": self.total_missing,
            "total_incorrect": self.total_incorrect,
            "total_both_missing": self.total_both_missing,
            "overall_field_accuracy_pct": self.overall_field_accuracy_pct,
            "category_metrics": self.category_metrics,
            "field_metrics": self.field_metrics,
            "case_results": [
                {
                    "product_id": r.product_id,
                    "product_name": r.product_name,
                    "category": r.category,
                    "image_is_real": r.image_is_real,
                    "overall_confidence": r.overall_confidence,
                    "correct_count": r.correct_count,
                    "missing_count": r.missing_count,
                    "incorrect_count": r.incorrect_count,
                    "both_missing_count": r.both_missing_count,
                    "total_fields": r.total_fields,
                    "field_accuracy_pct": r.field_accuracy_pct,
                    "validation_status": r.validation_status,
                    "numerical_errors": r.numerical_errors,
                    "notes": r.notes,
                    "fields": [
                        {
                            "field_name": f.field_name,
                            "expected": f.expected,
                            "extracted": f.extracted,
                            "match": f.match,
                            "error_pct": f.error_pct,
                            "status": f.status,
                        }
                        for f in r.fields
                    ],
                }
                for r in self.case_results
            ],
        }


def _compare_values(expected: float | None, extracted: float | None) -> FieldValidationResult:
    """Compare expected vs extracted value for a single field."""
    if expected is None and extracted is None:
        return FieldValidationResult(
            field_name="", expected=None, extracted=None, match=True,
            error_pct=None, status="both_missing",
        )
    if expected is None and extracted is not None:
        return FieldValidationResult(
            field_name="", expected=None, extracted=extracted, match=False,
            error_pct=None, status="incorrect",
        )
    if expected is not None and extracted is None:
        return FieldValidationResult(
            field_name="", expected=expected, extracted=None, match=False,
            error_pct=None, status="missing",
        )
    # Both present - compare numerically
    error_pct = (0.0 if extracted == 0 else 100.0) if expected == 0 else abs((extracted - expected) / expected) * 100.0
    match = error_pct <= NUMERICAL_TOLERANCE_PCT
    status = "correct" if match else "incorrect"
    return FieldValidationResult(
        field_name="", expected=expected, extracted=extracted, match=match,
        error_pct=round(error_pct, 2), status=status,
    )


def validate_case(
    case: TestCase,
    extractor: NutritionExtractor,
    ocr_text_override: str | None = None,
) -> CaseValidationResult:
    """Validate a single test case against ground truth.

    If the test case has an image_path and no ocr_text_override is given,
    runs Tesseract OCR on the image automatically.
    """
    text = ocr_text_override
    image_ocr_confidence = None

    # If no text provided but image_path exists, run OCR on the image
    if (not text or not text.strip()) and case.image_path:
        try:
            ocr_result = ocr_from_image(case.image_path)
            text = ocr_result["raw_text"]
            image_ocr_confidence = ocr_result["confidence"]
        except Exception as exc:
            return CaseValidationResult(
                product_id=case.product_id,
                product_name=case.product_name,
                category=case.category,
                image_is_real=case.image_is_real,
                fields=[],
                overall_confidence=0.0,
                correct_count=0,
                missing_count=0,
                incorrect_count=0,
                both_missing_count=len(NUTRITION_FIELDS),
                total_fields=len(NUTRITION_FIELDS),
                field_accuracy_pct=0.0,
                numerical_errors={},
                validation_status="failed",
                notes=[f"OCR failed on image {case.image_path}: {exc}"],
            )
    elif not text or not text.strip():
        return CaseValidationResult(
            product_id=case.product_id,
            product_name=case.product_name,
            category=case.category,
            image_is_real=case.image_is_real,
            fields=[],
            overall_confidence=0.0,
            correct_count=0,
            missing_count=0,
            incorrect_count=0,
            both_missing_count=len(NUTRITION_FIELDS),
            total_fields=len(NUTRITION_FIELDS),
            field_accuracy_pct=0.0,
            numerical_errors={},
            validation_status="failed",
            notes=["No OCR text available for validation"],
        )

    extraction = extractor.extract(text)
    fields_result: list[FieldValidationResult] = []
    numerical_errors: dict[str, float] = {}
    notes: list[str] = []

    correct = 0
    missing = 0
    incorrect = 0
    both_missing = 0

    ref = case.reference
    for field_name in NUTRITION_FIELDS:
        expected = getattr(ref, field_name)
        field_info = extraction.get("fields", {}).get(field_name, {})
        extracted = field_info.get("value")
        field_conf = field_info.get("confidence", 0.0)

        result = _compare_values(expected, extracted)
        result.field_name = field_name
        fields_result.append(result)

        if result.status == "correct":
            correct += 1
        elif result.status == "missing":
            missing += 1
        elif result.status == "both_missing":
            both_missing += 1
        else:
            incorrect += 1
            if result.error_pct is not None:
                numerical_errors[field_name] = result.error_pct

        if result.status == "incorrect":
            notes.append(
                f"{field_name}: expected {expected}, extracted {extracted} "
                f"({result.error_pct:.1f}% off, confidence {field_conf})"
            )
        elif result.status == "missing" and expected is not None:
            notes.append(
                f"{field_name}: expected {expected}, but not extracted"
            )

    total_fields = len(NUTRITION_FIELDS)
    field_accuracy_pct = round((correct / total_fields) * 100, 2) if total_fields > 0 else 0.0
    overall_confidence = extraction.get("overall_confidence", 0.0)

    if incorrect == 0 and missing == 0 or incorrect == 0:
        validation_status = "passed"
    elif incorrect > correct:
        validation_status = "failed"
    else:
        validation_status = "needs_review"

    return CaseValidationResult(
        product_id=case.product_id,
        product_name=case.product_name,
        category=case.category,
        image_is_real=case.image_is_real,
        fields=fields_result,
        overall_confidence=overall_confidence,
        correct_count=correct,
        missing_count=missing,
        incorrect_count=incorrect,
        both_missing_count=both_missing,
        total_fields=total_fields,
        field_accuracy_pct=field_accuracy_pct,
        numerical_errors=numerical_errors,
        validation_status=validation_status,
        notes=notes,
    )


def validate_dataset(
    dataset: ValidationDataset,
    extractor: NutritionExtractor | None = None,
) -> ValidationReport:
    """Validate all cases in a dataset and produce a report."""
    if extractor is None:
        extractor = NutritionExtractor()

    case_results: list[CaseValidationResult] = []
    for case in dataset.cases:
        result = validate_case(case, extractor)
        case_results.append(result)

    total_fields_tested = sum(r.total_fields for r in case_results)
    total_correct = sum(r.correct_count for r in case_results)
    total_missing = sum(r.missing_count for r in case_results)
    total_incorrect = sum(r.incorrect_count for r in case_results)
    total_both_missing = sum(r.both_missing_count for r in case_results)
    overall_accuracy = round((total_correct / total_fields_tested) * 100, 2) if total_fields_tested > 0 else 0.0

    category_metrics: dict[str, dict[str, Any]] = {}
    for cat in sorted({c.category for c in dataset.cases}):
        cat_results = [r for r in case_results if r.category == cat]
        cat_correct = sum(r.correct_count for r in cat_results)
        cat_total = sum(r.total_fields for r in cat_results)
        cat_missing = sum(r.missing_count for r in cat_results)
        cat_incorrect = sum(r.incorrect_count for r in cat_results)
        category_metrics[cat] = {
            "cases": len(cat_results),
            "fields_tested": cat_total,
            "correct": cat_correct,
            "missing": cat_missing,
            "incorrect": cat_incorrect,
            "accuracy_pct": round((cat_correct / cat_total) * 100, 2) if cat_total > 0 else 0.0,
        }

    field_metrics: dict[str, dict[str, Any]] = {}
    for field_name in NUTRITION_FIELDS:
        field_results = [
            f for r in case_results for f in r.fields if f.field_name == field_name
        ]
        field_correct = sum(1 for f in field_results if f.status == "correct")
        field_missing = sum(1 for f in field_results if f.status == "missing")
        field_incorrect = sum(1 for f in field_results if f.status == "incorrect")
        field_both_missing = sum(1 for f in field_results if f.status == "both_missing")
        errors = [f.error_pct for f in field_results if f.error_pct is not None]
        avg_error = round(sum(errors) / len(errors), 2) if errors else None
        field_metrics[field_name] = {
            "total": len(field_results),
            "correct": field_correct,
            "missing": field_missing,
            "incorrect": field_incorrect,
            "both_missing": field_both_missing,
            "accuracy_pct": round((field_correct / len(field_results)) * 100, 2) if field_results else 0.0,
            "avg_error_pct": avg_error,
        }

    return ValidationReport(
        dataset_name=dataset.name,
        total_cases=len(dataset.cases),
        real_image_cases=dataset.real_image_count(),
        synthetic_cases=dataset.synthetic_count(),
        case_results=case_results,
        total_fields_tested=total_fields_tested,
        total_correct=total_correct,
        total_missing=total_missing,
        total_incorrect=total_incorrect,
        total_both_missing=total_both_missing,
        overall_field_accuracy_pct=overall_accuracy,
        category_metrics=category_metrics,
        field_metrics=field_metrics,
    )


def save_report(report: ValidationReport, path: str | Path) -> None:
    """Save validation report to JSON."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report.to_dict(), f, indent=2, ensure_ascii=False)


def print_summary(report: ValidationReport) -> None:
    """Print a human-readable summary of the validation report."""
    print("=" * 60)
    print("NUTRITION EXTRACTION VALIDATION REPORT")
    print("=" * 60)
    print(f"Dataset: {report.dataset_name}")
    print(f"Total cases: {report.total_cases}")
    print(f"  Real images: {report.real_image_cases}")
    print(f"  Synthetic fixtures: {report.synthetic_cases}")
    print()
    print("AGGREGATE METRICS")
    print("-" * 40)
    print(f"Total fields tested: {report.total_fields_tested}")
    print(f"Correct: {report.total_correct}")
    print(f"Missing: {report.total_missing}")
    print(f"Incorrect: {report.total_incorrect}")
    print(f"Both missing: {report.total_both_missing}")
    print(f"Overall field accuracy: {report.overall_field_accuracy_pct}%")
    print()
    print("PER-CATEGORY ACCURACY")
    print("-" * 40)
    for cat, metrics in report.category_metrics.items():
        print(f"  {cat}: {metrics['accuracy_pct']}% ({metrics['correct']}/{metrics['fields_tested']} fields, {metrics['cases']} cases)")
    print()
    print("PER-FIELD ACCURACY")
    print("-" * 40)
    for fname, metrics in report.field_metrics.items():
        avg_err = f" (avg error: {metrics['avg_error_pct']}%)" if metrics['avg_error_pct'] is not None else ""
        print(f"  {fname}: {metrics['accuracy_pct']}% ({metrics['correct']}/{metrics['total']}){avg_err}")
    print()
    print("CASE RESULTS")
    print("-" * 40)
    for r in report.case_results:
        status_icon = "✓" if r.validation_status == "passed" else ("✗" if r.validation_status == "failed" else "?")
        real_tag = " [REAL]" if r.image_is_real else " [SYNTHETIC]"
        print(f"  {status_icon} {r.product_id} {r.product_name}{real_tag} - {r.validation_status} ({r.field_accuracy_pct}% fields correct)")
        if r.notes:
            for note in r.notes:
                print(f"      - {note}")
    print("=" * 60)