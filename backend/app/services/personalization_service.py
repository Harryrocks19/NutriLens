"""Personalization Service — checks dietary preferences, avoid-lists, and health goals."""

import json
import logging
from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.analysis import AnalysisReason, AnalysisResult
from app.models.ingredient import ProductIngredient
from app.models.nutrition import NutritionFacts
from app.models.preferences import UserPreferences
from app.models.scan import Scan
from app.models.user_goals import UserGoal, UserRestriction
from app.models.user import User

logger = logging.getLogger(__name__)

_NON_VEG_KEYWORDS = [
    "chicken", "mutton", "beef", "pork", "fish", "egg", "eggs",
    "meat", "prawn", "shrimp", "crab", "lobster", "gelatin",
    "lard", "bacon", "ham", "sausage", "pepperoni", "salami",
    "anchovy", "tuna", "salmon", "cod", "fish sauce",
]

_NON_VEGAN_KEYWORDS = [
    "milk", "cream", "butter", "cheese", "paneer", "yogurt", "curd",
    "ghee", "casein", "whey", "lactose", "egg", "eggs", "albumin",
    "honey", "isinglass", "shellac", "carmine", "cochineal",
]

_GLUTEN_KEYWORDS = [
    "wheat", "barley", "rye", "oats", "maida", "atta", "semolina",
    "couscous", "bulgur", "farina", "spelt", "kamut", "triticale",
    "seitan", "malt", "brewer's yeast",
]

_DAIRY_KEYWORDS = [
    "milk", "cream", "butter", "cheese", "paneer", "yogurt", "curd",
    "ghee", "casein", "whey", "lactose", "milk solids", "skim milk",
    "whole milk", "buttermilk", "condensed milk", "evaporated milk",
]


class PersonalizationService:
    def __init__(self, db: Session):
        self.db = db

    def personalize_scan(
        self, user_id: str, scan_id: str
    ) -> dict[str, Any]:
        """Run personalization check on a scan's ingredients + nutrition."""
        scan = self.db.get(Scan, scan_id)
        if not scan or scan.user_id != user_id:
            raise NotFoundError("Scan not found.")

        user = self.db.get(User, user_id)
        if not user:
            raise NotFoundError("User not found.")

        preferences = self.db.query(UserPreferences).filter(
            UserPreferences.user_id == user_id
        ).first()

        goals = self.db.query(UserGoal).filter(
            UserGoal.user_id == user_id, UserGoal.active == True  # noqa: E712
        ).all()

        restrictions = self.db.query(UserRestriction).filter(
            UserRestriction.user_id == user_id, UserRestriction.active == True  # noqa: E712
        ).all()

        reasons: list[dict[str, Any]] = []

        if scan.product_id:
            product_ingredients = self.db.query(ProductIngredient).filter(
                ProductIngredient.product_id == scan.product_id
            ).all()

            ingredient_names = []
            for pi in product_ingredients:
                ingredient_obj = pi.ingredient
                if ingredient_obj:
                    ingredient_names.append(ingredient_obj.canonical_name.lower())

            if preferences and preferences.dietary_preference:
                dietary_reasons = self._check_dietary_preference(
                    preferences.dietary_preference, ingredient_names
                )
                reasons.extend(dietary_reasons)

            avoid_reasons = self._check_avoid_list(
                restrictions, ingredient_names
            )
            reasons.extend(avoid_reasons)

        nutrition = None
        if scan.product_id:
            nutrition = self.db.query(NutritionFacts).filter(
                NutritionFacts.product_id == scan.product_id
            ).first()

        if goals and nutrition:
            goal_reasons = self._check_health_goals(goals, nutrition)
            reasons.extend(goal_reasons)

        severity_weights = {"high": 25, "medium": 15, "low": 5}
        total_deduction = sum(
            severity_weights.get(r["severity"], 10) for r in reasons
        )
        suitability_score = max(0, min(100, 100 - total_deduction))

        analysis_result = AnalysisResult(
            scan_id=scan_id,
            suitability_score=suitability_score,
            confidence=0.9 if reasons else 1.0,
        )
        self.db.add(analysis_result)
        self.db.flush()

        for reason in reasons:
            self.db.add(AnalysisReason(
                analysis_result_id=analysis_result.id,
                reason_code=reason["reason_code"],
                weight=severity_weights.get(reason["severity"], 10),
                explanation=reason["message"],
            ))

        self.db.commit()
        self.db.refresh(analysis_result)

        return {
            "scan_id": scan_id,
            "user_id": user_id,
            "suitability_score": suitability_score,
            "reasons": reasons,
            "analysis_result_id": str(analysis_result.id),
        }

    def _check_dietary_preference(
        self, preference: str, ingredient_names: list[str]
    ) -> list[dict[str, Any]]:
        """Check if ingredients violate dietary preference."""
        reasons: list[dict[str, Any]] = []
        pref = preference.lower()

        if pref == "vegetarian":
            for name in ingredient_names:
                for kw in _NON_VEG_KEYWORDS:
                    if kw in name:
                        reasons.append({
                            "reason_code": "NON_VEG_INGREDIENT",
                            "ingredient_or_nutrient": name,
                            "severity": "high",
                            "message": f"Contains non-vegetarian ingredient: {name}",
                        })
                        break

        elif pref == "vegan":
            for name in ingredient_names:
                for kw in _NON_VEGAN_KEYWORDS:
                    if kw in name:
                        reasons.append({
                            "reason_code": "NON_VEGAN_INGREDIENT",
                            "ingredient_or_nutrient": name,
                            "severity": "high",
                            "message": f"Contains non-vegan ingredient: {name}",
                        })
                        break

        elif pref == "gluten_free":
            for name in ingredient_names:
                for kw in _GLUTEN_KEYWORDS:
                    if kw in name:
                        reasons.append({
                            "reason_code": "CONTAINS_GLUTEN",
                            "ingredient_or_nutrient": name,
                            "severity": "high",
                            "message": f"Contains gluten: {name}",
                        })
                        break

        elif pref == "dairy_free":
            for name in ingredient_names:
                for kw in _DAIRY_KEYWORDS:
                    if kw in name:
                        reasons.append({
                            "reason_code": "CONTAINS_DAIRY",
                            "ingredient_or_nutrient": name,
                            "severity": "high",
                            "message": f"Contains dairy: {name}",
                        })
                        break

        return reasons

    def _check_avoid_list(
        self, restrictions: list[UserRestriction], ingredient_names: list[str]
    ) -> list[dict[str, Any]]:
        """Check if ingredients match user's avoid-list."""
        reasons: list[dict[str, Any]] = []

        for restriction in restrictions:
            raw_value = (restriction.raw_value or "").lower()
            if not raw_value:
                continue

            matched = False
            for name in ingredient_names:
                if raw_value == name or raw_value in name or name in raw_value:
                    matched = True
                    break

            if matched:
                reasons.append({
                    "reason_code": "AVOID_LIST_MATCH",
                    "ingredient_or_nutrient": raw_value,
                    "severity": "medium",
                    "message": f"Avoid-listed ingredient found: {raw_value}",
                })

        return reasons

    def _check_health_goals(
        self, goals: list[UserGoal], nutrition: NutritionFacts
    ) -> list[dict[str, Any]]:
        """Check health goals against nutrition values."""
        reasons: list[dict[str, Any]] = []

        for goal in goals:
            code = goal.goal_code.lower()

            if code == "weight_loss":
                if nutrition.sugar_g and nutrition.sugar_g > 15:
                    reasons.append({
                        "reason_code": "HIGH_SUGAR",
                        "ingredient_or_nutrient": "sugar",
                        "severity": "medium",
                        "message": f"High sugar ({nutrition.sugar_g}g per serving) — not ideal for weight loss.",
                    })
                if nutrition.total_fat_g and nutrition.total_fat_g > 20:
                    reasons.append({
                        "reason_code": "HIGH_FAT",
                        "ingredient_or_nutrient": "total fat",
                        "severity": "medium",
                        "message": f"High fat ({nutrition.total_fat_g}g per serving) — not ideal for weight loss.",
                    })

            elif code == "heart_health":
                if nutrition.sodium_mg and nutrition.sodium_mg > 400:
                    reasons.append({
                        "reason_code": "HIGH_SODIUM",
                        "ingredient_or_nutrient": "sodium",
                        "severity": "high",
                        "message": f"High sodium ({nutrition.sodium_mg}mg per serving) — bad for heart health.",
                    })
                if nutrition.saturated_fat_g and nutrition.saturated_fat_g > 5:
                    reasons.append({
                        "reason_code": "HIGH_SATURATED_FAT",
                        "ingredient_or_nutrient": "saturated fat",
                        "severity": "high",
                        "message": f"High saturated fat ({nutrition.saturated_fat_g}g per serving) — bad for heart health.",
                    })

            elif code == "diabetes_friendly":
                if nutrition.sugar_g and nutrition.sugar_g > 10:
                    reasons.append({
                        "reason_code": "HIGH_SUGAR",
                        "ingredient_or_nutrient": "sugar",
                        "severity": "high",
                        "message": f"High sugar ({nutrition.sugar_g}g per serving) — not diabetes friendly.",
                    })
                if nutrition.total_carbs_g and nutrition.total_carbs_g > 50:
                    reasons.append({
                        "reason_code": "HIGH_REFINED_CARBS",
                        "ingredient_or_nutrient": "carbohydrates",
                        "severity": "medium",
                        "message": f"High carbs ({nutrition.total_carbs_g}g per serving) — may affect blood sugar.",
                    })

            elif code == "muscle_gain":
                if nutrition.protein_g and nutrition.protein_g < 10:
                    reasons.append({
                        "reason_code": "LOW_PROTEIN",
                        "ingredient_or_nutrient": "protein",
                        "severity": "low",
                        "message": f"Low protein ({nutrition.protein_g}g per serving) — not optimal for muscle gain.",
                    })

            elif code == "low_sodium":
                if nutrition.sodium_mg and nutrition.sodium_mg > 200:
                    reasons.append({
                        "reason_code": "HIGH_SODIUM",
                        "ingredient_or_nutrient": "sodium",
                        "severity": "high",
                        "message": f"High sodium ({nutrition.sodium_mg}mg per serving) — not low sodium.",
                    })

        return reasons
