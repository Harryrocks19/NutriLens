"""Scoring Engine — deterministic product scoring with methodology versioning."""

import json
import logging
from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.analysis import AnalysisReason, AnalysisResult, MethodologyVersion
from app.models.scan import Scan
from app.services.personalization_service import PersonalizationService

logger = logging.getLogger(__name__)

_SUGAR_HIGH = 22.5
_SUGAR_MEDIUM = 5.0
_SODIUM_HIGH = 400
_SODIUM_MEDIUM = 120
_SAT_FAT_HIGH = 5.0
_SAT_FAT_MEDIUM = 1.5
_FIBRE_HIGH = 6.0
_FIBRE_MEDIUM = 3.0
_PROTEIN_HIGH = 10.0
_PROTEIN_MEDIUM = 5.0

_ADDITIVE_HIGH_COUNT = 5
_ADDITIVE_MEDIUM_COUNT = 2
_FLAGGED_ADDITIVE_PENALTY = 15


class ScoringEngine:
    def __init__(self, db: Session):
        self.db = db

    def score_scan(
        self, user_id: str, scan_id: str
    ) -> dict[str, Any]:
        scan = self.db.get(Scan, scan_id)
        if not scan or scan.user_id != user_id:
            raise NotFoundError("Scan not found.")

        methodology = (
            self.db.query(MethodologyVersion)
            .filter(MethodologyVersion.status == "active")
            .order_by(MethodologyVersion.created_at.desc())
            .first()
        )
        if not methodology:
            # Create a default methodology version if none exists
            methodology = MethodologyVersion(
                name="NutriLens Default Scoring",
                version="1.0.0",
                formula_config=json.dumps({
                    "ingredient_weight": 0.35,
                    "nutrition_weight": 0.40,
                    "suitability_weight": 0.25,
                }),
                effective_from="2026-01-01",
                status="active",
            )
            self.db.add(methodology)
            self.db.flush()

        ingredient_score, ingredient_reasons = self._score_ingredients(scan)
        nutrition_score, nutrition_reasons = self._score_nutrition(scan)
        suitability_score, suitability_reasons = self._score_suitability(
            user_id, scan
        )

        overall_score = round(
            ingredient_score * 0.35
            + nutrition_score * 0.40
            + suitability_score * 0.25,
            2,
        )

        if overall_score >= 70:
            action_label = "Better Choice"
        elif overall_score >= 40:
            action_label = "Occasional Choice"
        else:
            action_label = "Not a Good Match"

        confidence = self._calculate_confidence(scan)
        all_reasons = ingredient_reasons + nutrition_reasons + suitability_reasons

        result = AnalysisResult(
            scan_id=scan_id,
            methodology_version_id=str(methodology.id),
            ingredient_score=ingredient_score,
            nutrition_score=nutrition_score,
            suitability_score=suitability_score,
            overall_score=overall_score,
            action_label=action_label,
            confidence=confidence,
        )
        self.db.add(result)
        self.db.flush()

        for reason in all_reasons:
            self.db.add(AnalysisReason(
                analysis_result_id=result.id,
                reason_code=reason["reason_code"],
                weight=reason["weight"],
                explanation=reason["message"],
            ))

        self.db.commit()
        self.db.refresh(result)

        scan.status = "analyzed"
        self.db.commit()

        return {
            "scan_id": scan_id,
            "methodology_version_id": str(methodology.id),
            "methodology_version": methodology.version,
            "ingredient_score": ingredient_score,
            "nutrition_score": nutrition_score,
            "suitability_score": suitability_score,
            "overall_score": overall_score,
            "action_label": action_label,
            "confidence": confidence,
            "reasons": all_reasons,
            "analysis_result_id": str(result.id),
        }

    def _score_ingredients(
        self, scan: Scan
    ) -> tuple[float, list[dict[str, Any]]]:
        reasons: list[dict[str, Any]] = []
        score = 100.0

        if not scan.product_id:
            return 50.0, [{
                "reason_code": "NO_PRODUCT_LINKED",
                "weight": 50,
                "message": "No product linked — ingredient score is estimated.",
            }]

        from app.models.ingredient import ProductIngredient
        product_ingredients = self.db.query(ProductIngredient).filter(
            ProductIngredient.product_id == scan.product_id
        ).all()

        if not product_ingredients:
            return 60.0, [{
                "reason_code": "NO_INGREDIENTS_FOUND",
                "weight": 40,
                "message": "No ingredients found for this product.",
            }]

        additive_count = 0
        flagged_count = 0
        flagged_names: list[str] = []

        for pi in product_ingredients:
            ing = pi.ingredient
            if not ing:
                continue
            if ing.type == "additive":
                additive_count += 1
                if ing.ins_code in ("320", "321", "319", "171", "250"):
                    flagged_count += 1
                    flagged_names.append(ing.canonical_name)

        if additive_count >= _ADDITIVE_HIGH_COUNT:
            score -= 30
            reasons.append({
                "reason_code": "HIGH_ADDITIVE_COUNT",
                "weight": 30,
                "message": f"High additive count ({additive_count} additives).",
            })
        elif additive_count >= _ADDITIVE_MEDIUM_COUNT:
            score -= 15
            reasons.append({
                "reason_code": "MEDIUM_ADDITIVE_COUNT",
                "weight": 15,
                "message": f"Moderate additive count ({additive_count} additives).",
            })

        if flagged_count > 0:
            score -= min(flagged_count * _FLAGGED_ADDITIVE_PENALTY, 40)
            reasons.append({
                "reason_code": "FLAGGED_ADDITIVES",
                "weight": min(flagged_count * _FLAGGED_ADDITIVE_PENALTY, 40),
                "message": f"Flagged additives: {', '.join(flagged_names)}.",
            })

        if additive_count == 0:
            score = min(100, score + 10)

        return max(0, min(100, round(score, 2))), reasons

    def _score_nutrition(
        self, scan: Scan
    ) -> tuple[float, list[dict[str, Any]]]:
        reasons: list[dict[str, Any]] = []
        score = 100.0

        if not scan.product_id:
            return 50.0, [{
                "reason_code": "NO_NUTRITION_DATA",
                "weight": 50,
                "message": "No nutrition data available.",
            }]

        from app.models.nutrition import NutritionFacts
        nutrition = self.db.query(NutritionFacts).filter(
            NutritionFacts.product_id == scan.product_id
        ).first()

        if not nutrition:
            return 50.0, [{
                "reason_code": "NO_NUTRITION_FACTS",
                "weight": 50,
                "message": "Nutrition facts not available for this product.",
            }]

        if nutrition.sugar_g is not None:
            if nutrition.sugar_g > _SUGAR_HIGH:
                score -= 20
                reasons.append({
                    "reason_code": "HIGH_SUGAR",
                    "weight": 20,
                    "message": f"High sugar ({nutrition.sugar_g}g per 100g).",
                })
            elif nutrition.sugar_g > _SUGAR_MEDIUM:
                score -= 10
                reasons.append({
                    "reason_code": "MEDIUM_SUGAR",
                    "weight": 10,
                    "message": f"Moderate sugar ({nutrition.sugar_g}g per 100g).",
                })

        if nutrition.sodium_mg is not None:
            if nutrition.sodium_mg > _SODIUM_HIGH:
                score -= 20
                reasons.append({
                    "reason_code": "HIGH_SODIUM",
                    "weight": 20,
                    "message": f"High sodium ({nutrition.sodium_mg}mg per 100g).",
                })
            elif nutrition.sodium_mg > _SODIUM_MEDIUM:
                score -= 10
                reasons.append({
                    "reason_code": "MEDIUM_SODIUM",
                    "weight": 10,
                    "message": f"Moderate sodium ({nutrition.sodium_mg}mg per 100g).",
                })

        return max(0, min(100, round(score, 2))), reasons

        if nutrition.saturated_fat_g is not None:
            if nutrition.saturated_fat_g > _SAT_FAT_HIGH:
                score -= 15
                reasons.append({
                    "reason_code": "HIGH_SATURATED_FAT",
                    "weight": 15,
                    "message": f"High saturated fat ({nutrition.saturated_fat_g}g per 100g).",
                })
            elif nutrition.saturated_fat_g > _SAT_FAT_MEDIUM:
                score -= 7
                reasons.append({
                    "reason_code": "MEDIUM_SATURATED_FAT",
                    "weight": 7,
                    "message": f"Moderate saturated fat ({nutrition.saturated_fat_g}g per 100g).",
                })

        if nutrition.dietary_fibre_g is not None:
            if nutrition.dietary_fibre_g >= _FIBRE_HIGH:
                score = min(100, score + 5)
            elif nutrition.dietary_fibre_g >= _FIBRE_MEDIUM:
                score = min(100, score + 2)

        if nutrition.protein_g is not None:
            if nutrition.protein_g >= _PROTEIN_HIGH:
                score = min(100, score + 5)
            elif nutrition.protein_g >= _PROTEIN_MEDIUM:
                score = min(100, score + 2)

        return max(0, min(100, round(score, 2))), reasons

    def _score_suitability(
        self, user_id: str, scan: Scan
    ) -> tuple[float, list[dict[str, Any]]]:
        reasons: list[dict[str, Any]] = []

        personalization = PersonalizationService(self.db)
        personal_result = personalization.personalize_scan(user_id, scan.id)

        suitability_score = personal_result["suitability_score"]
        personal_reasons = personal_result["reasons"]

        severity_weights = {"high": 25, "medium": 15, "low": 5}
        for r in personal_reasons:
            reasons.append({
                "reason_code": r["reason_code"],
                "weight": severity_weights.get(r["severity"], 15),
                "message": r["message"],
            })

        return suitability_score, reasons

    def _calculate_confidence(self, scan: Scan) -> float:
        confidence = 0.5
        if scan.ocr_confidence:
            confidence += scan.ocr_confidence * 0.3
        if scan.product_id:
            confidence += 0.2
        if scan.raw_ocr_text:
            confidence += 0.1
        return round(min(1.0, confidence), 2)


class ScoringService:
    def __init__(self, db: Session):
        self.db = db
        self.engine = ScoringEngine(db)

    def analyze_scan(self, user_id: str, scan_id: str) -> dict[str, Any]:
        return self.engine.score_scan(user_id, scan_id)

    def get_analysis_result(
        self, user_id: str, scan_id: str
    ) -> dict[str, Any]:
        scan = self.db.get(Scan, scan_id)
        if not scan or scan.user_id != user_id:
            raise NotFoundError("Scan not found.")

        result = (
            self.db.query(AnalysisResult)
            .filter(AnalysisResult.scan_id == scan_id)
            .order_by(AnalysisResult.created_at.desc())
            .first()
        )
        if not result:
            raise NotFoundError("No analysis found for this scan.")

        reasons = [
            {
                "reason_code": r.reason_code,
                "weight": r.weight,
                "explanation": r.explanation,
            }
            for r in result.reasons
        ]

        return {
            "scan_id": scan_id,
            "analysis_result_id": str(result.id),
            "methodology_version_id": str(result.methodology_version_id) if result.methodology_version_id else None,
            "ingredient_score": result.ingredient_score,
            "nutrition_score": result.nutrition_score,
            "suitability_score": result.suitability_score,
            "overall_score": result.overall_score,
            "action_label": result.action_label,
            "confidence": result.confidence,
            "reasons": reasons,
            "created_at": result.created_at.isoformat() if result.created_at else None,
        }