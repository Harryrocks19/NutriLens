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
    """Parses raw OCR nutrition text into structured nutrient values."""

    MAX_ENERGY_KCAL_PER_100G = 900.0
    MAX_FAT_G_PER_100G = 100.0
    KJ_TO_KCAL = 0.239006

    def parse(self, raw_text: str) -> dict[str, Any]:
        if not raw_text or not raw_text.strip():
            raise ValidationError("No nutrition text provided.")

        text = raw_text.strip()
        serving_info = self._extract_serving_size(text)
        nutrients = self._extract_nutrients(text)

        if nutrients.get("energy_kj") is not None and nutrients.get("energy_kcal") is None:
            nutrients["energy_kcal"] = round(nutrients["energy_kj"] * self.KJ_TO_KCAL, 2)

        self._validate(nutrients, serving_info)
        per_100g = self._normalize_to_100g(nutrients, serving_info)
        confidence = self._calculate_confidence(nutrients, serving_info)

        return {
            "serving_size": serving_info.get("raw"),
            "serving_value": serving_info.get("value"),
            "serving_unit": serving_info.get("unit"),
            **nutrients,
            "per_100g": per_100g,
            "confidence": confidence,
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

        if scan.product_id:
            nutrition = self.db.query(NutritionFacts).filter(
                NutritionFacts.product_id == scan.product_id
            ).first()
            if nutrition:
                for key, value in parsed.items():
                    if hasattr(nutrition, key) and value is not None:
                        setattr(nutrition, key, value)
                nutrition.source = "ocr"
            else:
                nutrition = NutritionFacts(
                    product_id=scan.product_id,
                    serving_value=parsed.get("serving_value"),
                    serving_unit=parsed.get("serving_unit"),
                    energy_kcal=parsed.get("energy_kcal"),
                    total_fat_g=parsed.get("total_fat_g"),
                    saturated_fat_g=parsed.get("saturated_fat_g"),
                    trans_fat_g=parsed.get("trans_fat_g"),
                    total_carbs_g=parsed.get("total_carbs_g"),
                    sugar_g=parsed.get("sugar_g"),
                    added_sugar_g=parsed.get("added_sugar_g"),
                    dietary_fibre_g=parsed.get("dietary_fibre_g"),
                    protein_g=parsed.get("protein_g"),
                    sodium_mg=parsed.get("sodium_mg"),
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
