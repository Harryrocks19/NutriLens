"""Nutrition Engine — parses raw OCR nutrition table text into structured values."""

import logging
import re
from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationError
from app.models.nutrition import NutritionFacts
from app.models.scan import Scan

logger = logging.getLogger(__name__)


class NutritionParserService:
    """Parses raw OCR nutrition text into structured nutrient values.

    Uses NutritionExtractor as the primary extraction mechanism (deterministic,
    no LLM required). Provides validation, normalization to per-100g, and
    serving-size handling.
    """

    MAX_ENERGY_KCAL_PER_100G = 900.0
    MAX_FAT_G_PER_100G = 100.0
    KJ_TO_KCAL = 0.239006

    def __init__(self) -> None:
        self.extractor = NutritionExtractor()

    def parse(self, raw_text: str) -> dict[str, Any]:
        if not raw_text or not raw_text.strip():
            raise ValidationError("No nutrition text provided.")

        extraction = self.extractor.extract(raw_text)
        serving = extraction["serving"]
        fields = extraction["fields"]

        # Build flat nutrients dict for backward compatibility
        nutrients: dict[str, float | None] = {}
        field_details: dict[str, dict[str, Any]] = {}
        for key, field_info in fields.items():
            nutrients[key] = field_info.get("value")
            field_details[key] = {
                "value": field_info.get("value"),
                "confidence": field_info.get("confidence"),
                "status": field_info.get("status", "missing"),
                "source": field_info.get("source", "ocr_regex"),
            }

        # Energy kJ -> kcal already handled in extractor

        # Validate
        self._validate(nutrients, serving)

        # Normalize to per-100g
        per_100g = self._normalize_to_100g(nutrients, serving)

        return {
            **nutrients,
            "serving_size": serving.get("raw"),
            "serving_value": serving.get("value"),
            "serving_unit": serving.get("unit"),
            "serving_basis": serving.get("basis"),
            "confidence": extraction["overall_confidence"],
            "overall_confidence": extraction["overall_confidence"],
            "fields": field_details,
            "per_100g": per_100g,
            "raw_text_snippet": raw_text[:200],
        }

    def _extract_serving_size(self, text: str) -> dict[str, Any]:
        result: dict[str, Any] = {"raw": None, "value": None, "unit": None}
        patterns = [
            r"serving\s*size[:\s]*([\d.]+)\s*(g|ml|kg|l)\b",
            r"per\s*serving\s*\(([\d.]+)\s*(g|ml|kg|l)\)",
            r"([\d.]+)\s*(g|ml|kg|l)\s*per\s*serving",
            r"per\s*100\s*(g|ml)",
        ]
        for pattern in patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                result["raw"] = m.group(0)
                if len(m.groups()) >= 2:
                    try:
                        result["value"] = float(m.group(1))
                    except (ValueError, IndexError):
                        pass
                    result["unit"] = m.group(2).lower()
                elif len(m.groups()) == 1:
                    result["unit"] = m.group(1).lower()
                    result["value"] = 100.0
                break
        return result

    def _extract_nutrients(self, text: str) -> dict[str, float | None]:
        nutrients: dict[str, float | None] = {
            "energy_kcal": None, "energy_kj": None, "total_fat_g": None,
            "saturated_fat_g": None, "trans_fat_g": None, "total_carbs_g": None,
            "sugar_g": None, "added_sugar_g": None, "dietary_fibre_g": None,
            "protein_g": None, "sodium_mg": None,
        }
        m = re.search(r"energy[:\s]*([\d.]+)\s*kcal\b", text, re.IGNORECASE)
        if m:
            nutrients["energy_kcal"] = float(m.group(1))
        m = re.search(r"energy[:\s]*([\d.]+)\s*kJ\b", text, re.IGNORECASE)
        if m:
            nutrients["energy_kj"] = float(m.group(1))
        m = re.search(r"total\s*fat[:\s]*([\d.]+)\s*g\b", text, re.IGNORECASE)
        if m:
            nutrients["total_fat_g"] = float(m.group(1))
        m = re.search(r"saturat\w*\s*fat[:\s]*([\d.]+)\s*g\b", text, re.IGNORECASE)
        if m:
            nutrients["saturated_fat_g"] = float(m.group(1))
        m = re.search(r"trans\s*fat[:\s]*([\d.]+)\s*g\b", text, re.IGNORECASE)
        if m:
            nutrients["trans_fat_g"] = float(m.group(1))
        m = re.search(r"(?:total\s*)?carbohydrate\w*[:\s]*([\d.]+)\s*g\b", text, re.IGNORECASE)
        if m:
            nutrients["total_carbs_g"] = float(m.group(1))
        m = re.search(r"sugar\w*[:\s]*([\d.]+)\s*g\b", text, re.IGNORECASE)
        if m:
            nutrients["sugar_g"] = float(m.group(1))
        m = re.search(r"added\s*sugar\w*[:\s]*([\d.]+)\s*g\b", text, re.IGNORECASE)
        if m:
            nutrients["added_sugar_g"] = float(m.group(1))
        m = re.search(r"(?:dietary\s*)?fibre\w*[:\s]*([\d.]+)\s*g\b", text, re.IGNORECASE)
        if m:
            nutrients["dietary_fibre_g"] = float(m.group(1))
        if nutrients["dietary_fibre_g"] is None:
            m = re.search(r"(?:dietary\s*)?fiber\w*[:\s]*([\d.]+)\s*g\b", text, re.IGNORECASE)
            if m:
                nutrients["dietary_fibre_g"] = float(m.group(1))
        m = re.search(r"protein\w*[:\s]*([\d.]+)\s*g\b", text, re.IGNORECASE)
        if m:
            nutrients["protein_g"] = float(m.group(1))
        m = re.search(r"sodium\w*[:\s]*([\d.]+)\s*mg\b", text, re.IGNORECASE)
        if m:
            nutrients["sodium_mg"] = float(m.group(1))
        return nutrients

    def _validate(
        self, nutrients: dict[str, float | None], serving_info: dict[str, Any]
    ) -> None:
        if nutrients.get("energy_kcal") is not None:
            if nutrients["energy_kcal"] < 0:
                raise ValidationError("Energy cannot be negative.")
            serving_val = serving_info.get("value") or 100
            energy_per_100g = nutrients["energy_kcal"] * (100.0 / serving_val)
            if energy_per_100g > self.MAX_ENERGY_KCAL_PER_100G:
                raise ValidationError(
                    f"Energy {energy_per_100g:.1f} kcal/100g exceeds maximum "
                    f"{self.MAX_ENERGY_KCAL_PER_100G} kcal/100g."
                )
        if nutrients.get("total_fat_g") is not None:
            if nutrients["total_fat_g"] < 0:
                raise ValidationError("Fat cannot be negative.")
            serving_val = serving_info.get("value") or 100
            fat_per_100g = nutrients["total_fat_g"] * (100.0 / serving_val)
            if fat_per_100g > self.MAX_FAT_G_PER_100G:
                raise ValidationError(
                    f"Total fat {fat_per_100g:.1f} g/100g exceeds maximum "
                    f"{self.MAX_FAT_G_PER_100G} g/100g."
                )

    def _normalize_to_100g(
        self, nutrients: dict[str, float | None], serving_info: dict[str, Any]
    ) -> dict[str, float | None]:
        serving_val = serving_info.get("value")
        if not serving_val or serving_val <= 0:
            return {k: v for k, v in nutrients.items() if k != "energy_kj"}
        factor = 100.0 / serving_val
        result: dict[str, float | None] = {}
        for key, value in nutrients.items():
            if value is None:
                result[key] = None
            elif key == "energy_kj":
                continue
            else:
                result[key] = round(value * factor, 2)
        return result

    def _calculate_confidence(
        self, nutrients: dict[str, float | None], serving_info: dict[str, Any]
    ) -> float:
        key_fields = [
            "energy_kcal", "total_fat_g", "total_carbs_g",
            "sugar_g", "protein_g", "sodium_mg",
        ]
        found = sum(1 for f in key_fields if nutrients.get(f) is not None)
        base = found / len(key_fields)
        if serving_info.get("value") is not None:
            base = min(base + 0.1, 1.0)
        return round(base, 2)


class NutritionService:
    def __init__(self, db: Session):
        self.db = db
        self.parser = NutritionParserService()

    def parse_scan_nutrition(self, user_id: str, scan_id: str) -> dict[str, Any]:
        scan = self.db.get(Scan, scan_id)
        if not scan or scan.user_id != user_id:
            raise NotFoundError("Scan not found.")

        raw_text = scan.ocr_nutrition_raw
        if not raw_text:
            raise NotFoundError("Scan has no nutrition OCR text to parse.")

        import json
        try:
            nutrition_data = json.loads(raw_text) if isinstance(raw_text, str) else raw_text
        except (json.JSONDecodeError, TypeError):
            nutrition_data = {"raw": raw_text}

        text_parts = []
        if isinstance(nutrition_data, dict):
            for k, v in nutrition_data.items():
                if v is not None:
                    text_parts.append(f"{k}: {v}")
        else:
            text_parts.append(str(nutrition_data))

        parsed_text = "; ".join(text_parts)
        parsed = self.parser.parse(parsed_text)

        # Extract flat values from field details for NutritionFacts storage
        flat_nutrients: dict[str, float | None] = {}
        for key, field_info in parsed.get("fields", {}).items():
            flat_nutrients[key] = field_info.get("value")

        if scan.product_id:
            nutrition = self.db.query(NutritionFacts).filter(
                NutritionFacts.product_id == scan.product_id
            ).first()
            if nutrition:
                nutrition.serving_value = parsed.get("serving_value")
                nutrition.serving_unit = parsed.get("serving_unit")
                nutrition.energy_kcal = flat_nutrients.get("energy_kcal")
                nutrition.total_fat_g = flat_nutrients.get("total_fat_g")
                nutrition.saturated_fat_g = flat_nutrients.get("saturated_fat_g")
                nutrition.trans_fat_g = flat_nutrients.get("trans_fat_g")
                nutrition.total_carbs_g = flat_nutrients.get("total_carbs_g")
                nutrition.sugar_g = flat_nutrients.get("sugar_g")
                nutrition.added_sugar_g = flat_nutrients.get("added_sugar_g")
                nutrition.dietary_fibre_g = flat_nutrients.get("dietary_fibre_g")
                nutrition.protein_g = flat_nutrients.get("protein_g")
                nutrition.sodium_mg = flat_nutrients.get("sodium_mg")
                nutrition.source = "ocr"
            else:
                nutrition = NutritionFacts(
                    product_id=scan.product_id,
                    serving_value=parsed.get("serving_value"),
                    serving_unit=parsed.get("serving_unit"),
                    energy_kcal=flat_nutrients.get("energy_kcal"),
                    total_fat_g=flat_nutrients.get("total_fat_g"),
                    saturated_fat_g=flat_nutrients.get("saturated_fat_g"),
                    trans_fat_g=flat_nutrients.get("trans_fat_g"),
                    total_carbs_g=flat_nutrients.get("total_carbs_g"),
                    sugar_g=flat_nutrients.get("sugar_g"),
                    added_sugar_g=flat_nutrients.get("added_sugar_g"),
                    dietary_fibre_g=flat_nutrients.get("dietary_fibre_g"),
                    protein_g=flat_nutrients.get("protein_g"),
                    sodium_mg=flat_nutrients.get("sodium_mg"),
                    source="ocr",
                )
                self.db.add(nutrition)
            self.db.commit()
            self.db.refresh(nutrition)

        return {
            "scan_id": scan_id,
            "parsed": parsed,
            "nutrition_facts_id": str(nutrition.id) if scan.product_id else None,
        }


def _clean_number(value_str: str) -> float | None:
    if not value_str:
        return None
    cleaned = value_str.replace(" ", "").replace("\u00a0", "")
    if not cleaned:
        return None
    if "," in cleaned and "." not in cleaned:
        cleaned = cleaned.replace(",", ".")
    cleaned = cleaned.replace(",", "")
    cleaned = re.sub(r"(?<=\d)O(?=\d)", "0", cleaned)
    cleaned = re.sub(r"(?<=\d)l(?=\d)", "1", cleaned)
    cleaned = re.sub(r"(?<=\d)S(?=\d)", "5", cleaned)
    cleaned = cleaned.strip()
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _extract_field(text: str, patterns: list[str]) -> float | None:
    for pattern in patterns:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            val = _clean_number(m.group(1))
            if val is not None:
                return val
    return None


def _extract_serving_size(text: str) -> dict[str, Any]:
    result: dict[str, Any] = {"raw": None, "value": None, "unit": None, "basis": None}
    patterns = [
        # Per 100g/ml basis
        (r"per\s*100\s*(g|ml)\b", "per_100g", 100.0),
        # Serving size: 30g
        (r"serving\s*size[:\\s]*([\d.,]+)\s*(g|ml|kg|l)\b", "per_serving", None),
        # Per serving (30g)
        (r"per\s*serving\s*\\(([\d.,]+)\s*(g|ml|kg|l)\\)", "per_serving", None),
        # 30g per serving
        (r"([\d.,]+)\s*(g|ml|kg|l)\s*per\s*serving", "per_serving", None),
    ]
    for pattern, basis, default_value in patterns:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            result["raw"] = m.group(0)
            if default_value is not None:
                result["value"] = default_value
                result["unit"] = m.group(1).lower()
                result["basis"] = basis
            else:
                try:
                    result["value"] = float(m.group(1).replace(",", "."))
                except (ValueError, IndexError):
                    pass
                result["unit"] = m.group(2).lower()
                result["basis"] = basis
            return result
    return result


class NutritionExtractor:
    def __init__(self) -> None:
        self.patterns = {
            "energy_kcal": (
                [
                    r"energy\s*[:\-]?\s*([\d.,]+)\s*kcal\b",
                    r"kcal\s*[:\-]?\s*([\d.,]+)\b",
                    r"calories?\s*[:\-]?\s*([\d.,]+)\b",
                ],
                0, 900, "kcal",
            ),
            "energy_kj": (
                [
                    r"energy\s*[:\-]?\s*([\d.,]+)\s*k[jJ]\b",
                    r"k[jJ]\s*[:\-]?\s*([\d.,]+)\b",
                ],
                0, 4000, "kJ",
            ),
            "total_fat_g": (
                [
                    r"total\s*fat\s*[:\-]?\s*([\d.,]+)\s*g\b",
                    r"fat\s*[:\-]?\s*([\d.,]+)\s*g\b",
                ],
                0, 100, "g",
            ),
            "saturated_fat_g": (
                [
                    r"saturat\w*\s*fat\s*[:\-]?\s*([\d.,]+)\s*g\b",
                ],
                0, 100, "g",
            ),
            "trans_fat_g": (
                [
                    r"trans\s*fat\s*[:\-]?\s*([\d.,]+)\s*g\b",
                ],
                0, 100, "g",
            ),
            "total_carbs_g": (
                [
                    r"(?:total\s*)?carbohydrate\w*\s*[:\-]?\s*([\d.,]+)\s*g\b",
                ],
                0, 100, "g",
            ),
            "sugar_g": (
                [
                    r"sugar\w*\s*[:\-]?\s*([\d.,]+)\s*g\b",
                ],
                0, 100, "g",
            ),
            "added_sugar_g": (
                [
                    r"added\s*sugar\w*\s*[:\-]?\s*([\d.,]+)\s*g\b",
                ],
                0, 100, "g",
            ),
            "dietary_fibre_g": (
                [
                    r"(?:dietary\s*)?fibre\w*\s*[:\-]?\s*([\d.,]+)\s*g\b",
                    r"(?:dietary\s*)?fiber\w*\s*[:\-]?\s*([\d.,]+)\s*g\b",
                ],
                0, 100, "g",
            ),
            "protein_g": (
                [
                    r"protein\w*\s*[:\-]?\s*([\d.,]+)\s*g\b",
                ],
                0, 100, "g",
            ),
            "sodium_mg": (
                [
                    r"sodium\w*\s*[:\-]?\s*([\d.,]+)\s*mg\b",
                ],
                0, 5000, "mg",
            ),
        }

    def extract(self, raw_text: str) -> dict[str, Any]:
        if not raw_text or not raw_text.strip():
            return {
                "serving": {"raw": None, "value": None, "unit": None, "basis": None},
                "fields": {},
                "overall_confidence": 0.0,
            }

        text = raw_text.strip()
        serving = _extract_serving_size(text)

        fields: dict[str, dict[str, Any]] = {}
        key_fields = [
            "energy_kcal", "total_fat_g", "total_carbs_g",
            "sugar_g", "protein_g", "sodium_mg",
        ]
        found_count = 0

        for canonical_key, (patterns, min_val, max_val, unit) in self.patterns.items():
            val = None
            confidence = 0.0
            for pattern in patterns:
                m = re.search(pattern, text, re.IGNORECASE)
                if m:
                    val = _clean_number(m.group(1))
                    if val is not None:
                        # Base confidence for any successful regex match
                        confidence = 0.9
                        # Reduce confidence if value is near max range (less certain)
                        if max_val > 0 and val > max_val * 0.9:
                            confidence -= 0.1
                        # Round to 2 decimals
                        confidence = round(max(0.0, min(1.0, confidence)), 2)
                        break
            status = "extracted" if val is not None else "missing"
            if val is not None:
                found_count += 1
            fields[canonical_key] = {
                "value": val,
                "confidence": confidence,
                "status": status,
                "source": "ocr_regex",
            }

        # Energy kJ -> kcal conversion
        if (
            fields.get("energy_kj", {}).get("value") is not None
            and fields.get("energy_kcal", {}).get("value") is None
        ):
            kj_val = fields["energy_kj"]["value"]
            kcal_val = round(kj_val * KJ_TO_KCAL, 2)
            fields["energy_kcal"] = {
                "value": kcal_val,
                "confidence": round(fields["energy_kj"]["confidence"] - 0.1, 2),
                "status": "converted",
                "source": "ocr_kj_conversion",
            }
            found_count += 1

        # Conflict detection: if both energy_kcal and energy_kj are present,
        # verify they are consistent after conversion
        kcal_val = fields.get("energy_kcal", {}).get("value")
        kj_val = fields.get("energy_kj", {}).get("value")
        if kcal_val is not None and kj_val is not None:
            expected_kcal = round(kj_val * KJ_TO_KCAL, 2)
            if abs(kcal_val - expected_kcal) > 5.0:
                fields["energy_kcal"]["confidence"] = round(
                    max(0.0, fields["energy_kcal"]["confidence"] - 0.2), 2
                )
                fields["energy_kj"]["confidence"] = round(
                    max(0.0, fields["energy_kj"]["confidence"] - 0.2), 2
                )
                fields["energy_kcal"]["status"] = "conflicting"
                fields["energy_kj"]["status"] = "conflicting"

        # Nutritional consistency: sugar should not exceed total carbs
        sugar = fields.get("sugar_g", {}).get("value")
        carbs = fields.get("total_carbs_g", {}).get("value")
        if sugar is not None and carbs is not None and sugar > carbs:
            fields["sugar_g"]["confidence"] = round(
                max(0.0, fields["sugar_g"]["confidence"] - 0.2), 2
            )
            fields["total_carbs_g"]["confidence"] = round(
                max(0.0, fields["total_carbs_g"]["confidence"] - 0.2), 2
            )
            fields["sugar_g"]["status"] = "inconsistent"
            fields["total_carbs_g"]["status"] = "inconsistent"

        if key_fields:
            key_found = sum(1 for f in key_fields if fields.get(f, {}).get("value") is not None)
            base_conf = key_found / len(key_fields)
            found_confs = [
                fields[f]["confidence"]
                for f in key_fields
                if fields.get(f, {}).get("value") is not None
            ]
            avg_conf = sum(found_confs) / len(found_confs) if found_confs else 0.0
            overall = round((base_conf * 0.7 + avg_conf * 0.3), 2)
        else:
            overall = 0.0

        if serving.get("value") is not None:
            overall = min(overall + 0.1, 1.0)

        return {
            "serving": serving,
            "fields": fields,
            "overall_confidence": round(overall, 2),
        }


CONFIDENCE_HIGH = 0.9
CONFIDENCE_MEDIUM = 0.7
CONFIDENCE_LOW = 0.4
MAX_ENERGY_KCAL_PER_100G = 900.0
MAX_FAT_G_PER_100G = 100.0
KJ_TO_KCAL = 0.239006