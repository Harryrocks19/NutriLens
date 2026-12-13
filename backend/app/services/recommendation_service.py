"""Recommendation Engine — finds and ranks alternative products."""

import json
import logging
from typing import Any

from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import NotFoundError, ValidationError
from app.models.analysis import AnalysisResult, MethodologyVersion, Comparison, Recommendation
from app.models.nutrition import NutritionFacts
from app.models.product import Product
from app.models.scan import Scan
from app.models.user import User
from app.models.user_goals import UserGoal, UserRestriction
from app.models.preferences import UserPreferences
from app.services.personalization_service import PersonalizationService
from app.services.scoring_service import ScoringService

logger = logging.getLogger(__name__)

_DEFAULT_LIMIT = 5
_MAX_LIMIT = 20


class RecommendationService:
    def __init__(self, db: Session):
        self.db = db
        self.scoring = ScoringService(db)

    def get_recommendations(
        self, user_id: str, source_product_id: str, limit: int = _DEFAULT_LIMIT
    ) -> dict[str, Any]:
        limit = min(max(limit, 1), _MAX_LIMIT)

        source_product = self.db.get(Product, source_product_id)
        if not source_product:
            raise NotFoundError("Source product not found.")

        if not source_product.category_id:
            raise ValidationError("Source product has no category.")

        candidates = (
            self.db.query(Product)
            .options(joinedload(Product.nutrition_facts))
            .filter(
                Product.category_id == source_product.category_id,
                Product.id != source_product_id,
                Product.market == "IN",
                Product.status == "active",
            )
            .all()
        )

        candidates_with_nutrition = [
            c for c in candidates if c.nutrition_facts and len(c.nutrition_facts) > 0
        ]

        methodology = (
            self.db.query(MethodologyVersion)
            .filter(MethodologyVersion.status == "active")
            .order_by(MethodologyVersion.created_at.desc())
            .first()
        )
        if not methodology:
            methodology = MethodologyVersion(
                name="NutriLens Default Scoring",
                version="1.0.0",
                formula_config=json.dumps(
                    {
                        "ingredient_weight": 0.35,
                        "nutrition_weight": 0.40,
                        "suitability_weight": 0.25,
                    }
                ),
                effective_from="2026-01-01",
                status="active",
            )
            self.db.add(methodology)
            self.db.flush()

        scored_candidates = []
        for candidate in candidates_with_nutrition[:50]:
            temp_scan = Scan(
                user_id=user_id,
                product_id=candidate.id,
                input_type="recommendation",
                status="analyzed",
            )
            self.db.add(temp_scan)
            self.db.flush()

            result = self.scoring.engine.score_scan(user_id, str(temp_scan.id))
            scored_candidates.append(
                {
                    "product_id": str(candidate.id),
                    "product_name": candidate.name,
                    "brand": candidate.brand,
                    "barcode": candidate.barcode,
                    "category_id": str(candidate.category_id) if candidate.category_id else None,
                    "overall_score": result["overall_score"],
                    "ingredient_score": result["ingredient_score"],
                    "nutrition_score": result["nutrition_score"],
                    "suitability_score": result["suitability_score"],
                    "action_label": result["action_label"],
                    "confidence": result["confidence"],
                    "reasons": result["reasons"],
                    "nutrition": self._nutrition_summary(candidate),
                }
            )
            self.db.delete(temp_scan)

        scored_candidates.sort(
            key=lambda x: (x["suitability_score"], x["overall_score"]), reverse=True
        )

        top_candidates = scored_candidates[:limit]

        for rank, cand in enumerate(top_candidates, start=1):
            self.db.add(
                Recommendation(
                    user_id=user_id,
                    source_product_id=source_product_id,
                    candidate_product_id=cand["product_id"],
                    rank=rank,
                    score=cand["overall_score"],
                    reasons=json.dumps(cand["reasons"]),
                    methodology_version_id=str(methodology.id),
                )
            )

        self.db.commit()

        return {
            "source_product_id": source_product_id,
            "source_product_name": source_product.name,
            "recommendations": top_candidates,
            "methodology_version_id": str(methodology.id),
            "methodology_version": methodology.version,
            "count": len(top_candidates),
        }

    def _nutrition_summary(self, product: Product) -> dict[str, Any] | None:
        if not product.nutrition_facts:
            return None
        nf = product.nutrition_facts[0]
        return {
            "energy_kcal": nf.energy_kcal,
            "total_fat_g": nf.total_fat_g,
            "sugar_g": nf.sugar_g,
            "sodium_mg": nf.sodium_mg,
            "protein_g": nf.protein_g,
            "dietary_fibre_g": nf.dietary_fibre_g,
            "serving_value": nf.serving_value,
            "serving_unit": nf.serving_unit,
        }

    def compare_products(
        self, user_id: str, product_a_id: str, product_b_id: str
    ) -> dict[str, Any]:
        if product_a_id == product_b_id:
            raise ValidationError("Cannot compare a product with itself.")

        product_a = self.db.get(Product, product_a_id)
        product_b = self.db.get(Product, product_b_id)
        if not product_a or not product_b:
            raise NotFoundError("One or both products not found.")

        results: dict[str, Any] = {}
        for label, pid in [("a", product_a_id), ("b", product_b_id)]:
            temp_scan = Scan(
                user_id=user_id,
                product_id=pid,
                input_type="comparison",
                status="analyzed",
            )
            self.db.add(temp_scan)
            self.db.flush()

            result = self.scoring.engine.score_scan(user_id, str(temp_scan.id))
            results[label] = result
            self.db.delete(temp_scan)

        self.db.commit()

        score_a = results["a"]["overall_score"]
        score_b = results["b"]["overall_score"]
        if score_a >= score_b:
            winner = "a"
            winner_product = product_a
        else:
            winner = "b"
            winner_product = product_b

        nutrition_diff = self._compute_nutrient_diff(product_a, product_b)

        methodology = (
            self.db.query(MethodologyVersion)
            .filter(MethodologyVersion.status == "active")
            .order_by(MethodologyVersion.created_at.desc())
            .first()
        )
        methodology_id = str(methodology.id) if methodology else None

        self.db.add(
            Comparison(
                user_id=user_id,
                product_a_id=product_a_id,
                product_b_id=product_b_id,
                summary=json.dumps(
                    {
                        "winner": winner,
                        "winner_product_name": winner_product.name,
                        "score_a": score_a,
                        "score_b": score_b,
                        "nutrition_diff": nutrition_diff,
                    }
                ),
            )
        )
        self.db.commit()

        return {
            "comparison_id": methodology_id or "",
            "product_a": {
                "id": product_a_id,
                "name": product_a.name,
                "brand": product_a.brand,
                "barcode": product_a.barcode,
                "overall_score": score_a,
                "ingredient_score": results["a"]["ingredient_score"],
                "nutrition_score": results["a"]["nutrition_score"],
                "suitability_score": results["a"]["suitability_score"],
                "action_label": results["a"]["action_label"],
                "nutrition": self._nutrition_summary(product_a),
                "reasons": results["a"]["reasons"],
            },
            "product_b": {
                "id": product_b_id,
                "name": product_b.name,
                "brand": product_b.brand,
                "barcode": product_b.barcode,
                "overall_score": score_b,
                "ingredient_score": results["b"]["ingredient_score"],
                "nutrition_score": results["b"]["nutrition_score"],
                "suitability_score": results["b"]["suitability_score"],
                "action_label": results["b"]["action_label"],
                "nutrition": self._nutrition_summary(product_b),
                "reasons": results["b"]["reasons"],
            },
            "winner": winner,
            "winner_product_name": winner_product.name,
            "nutrition_diff": nutrition_diff,
            "methodology_version_id": methodology_id,
        }

    def _compute_nutrient_diff(
        self, product_a: Product, product_b: Product
    ) -> dict[str, Any]:
        na = product_a.nutrition_facts[0] if product_a.nutrition_facts else None
        nb = product_b.nutrition_facts[0] if product_b.nutrition_facts else None

        if not na or not nb:
            return {"available": False}

        fields = [
            ("energy_kcal", "Energy (kcal)"),
            ("total_fat_g", "Total Fat (g)"),
            ("saturated_fat_g", "Saturated Fat (g)"),
            ("sugar_g", "Sugar (g)"),
            ("sodium_mg", "Sodium (mg)"),
            ("protein_g", "Protein (g)"),
            ("dietary_fibre_g", "Dietary Fibre (g)"),
        ]

        diffs = {}
        for field, label in fields:
            va = getattr(na, field)
            vb = getattr(nb, field)
            if va is None or vb is None:
                continue
            diff = vb - va
            lower_better = field in ("sugar_g", "sodium_mg", "saturated_fat_g", "total_fat_g")
            if lower_better:
                better = "a" if va < vb else "b" if vb < va else "tie"
            else:
                better = "b" if vb > va else "a" if va > vb else "tie"

            diffs[field] = {
                "label": label,
                "product_a": va,
                "product_b": vb,
                "diff": round(diff, 2),
                "better": better,
            }

        return {"available": True, "diffs": diffs}


class ComparisonService:
    def __init__(self, db: Session):
        self.db = db

    def get_user_comparisons(self, user_id: str, limit: int = 20) -> list[dict[str, Any]]:
        comparisons = (
            self.db.query(Comparison)
            .filter(Comparison.user_id == user_id)
            .order_by(Comparison.created_at.desc())
            .limit(limit)
            .all()
        )

        result = []
        for comp in comparisons:
            product_a = self.db.get(Product, comp.product_a_id)
            product_b = self.db.get(Product, comp.product_b_id)
            summary = json.loads(comp.summary) if comp.summary else {}

            result.append(
                {
                    "id": str(comp.id),
                    "product_a": {
                        "id": comp.product_a_id,
                        "name": product_a.name if product_a else "Unknown",
                        "brand": product_a.brand if product_a else None,
                    },
                    "product_b": {
                        "id": comp.product_b_id,
                        "name": product_b.name if product_b else "Unknown",
                        "brand": product_b.brand if product_b else None,
                    },
                    "winner": summary.get("winner"),
                    "winner_product_name": summary.get("winner_product_name"),
                    "score_a": summary.get("score_a"),
                    "score_b": summary.get("score_b"),
                    "created_at": comp.created_at.isoformat() if comp.created_at else None,
                }
            )
        return result

    def get_comparison_detail(self, user_id: str, comparison_id: str) -> dict[str, Any]:
        comp = self.db.get(Comparison, comparison_id)
        if not comp or comp.user_id != user_id:
            raise NotFoundError("Comparison not found.")

        product_a = self.db.get(Product, comp.product_a_id)
        product_b = self.db.get(Product, comp.product_b_id)
        summary = json.loads(comp.summary) if comp.summary else {}

        return {
            "id": str(comp.id),
            "product_a": {
                "id": comp.product_a_id,
                "name": product_a.name if product_a else "Unknown",
                "brand": product_a.brand if product_a else None,
                "barcode": product_a.barcode if product_a else None,
                "nutrition": self._nutrition_summary(product_a),
            },
            "product_b": {
                "id": comp.product_b_id,
                "name": product_b.name if product_b else "Unknown",
                "brand": product_b.brand if product_b else None,
                "barcode": product_b.barcode if product_b else None,
                "nutrition": self._nutrition_summary(product_b),
            },
            "winner": summary.get("winner"),
            "winner_product_name": summary.get("winner_product_name"),
            "score_a": summary.get("score_a"),
            "score_b": summary.get("score_b"),
            "nutrition_diff": summary.get("nutrition_diff"),
            "created_at": comp.created_at.isoformat() if comp.created_at else None,
        }

    def _nutrition_summary(self, product: Product | None) -> dict[str, Any] | None:
        if not product or not product.nutrition_facts:
            return None
        nf = product.nutrition_facts[0]
        return {
            "energy_kcal": nf.energy_kcal,
            "total_fat_g": nf.total_fat_g,
            "sugar_g": nf.sugar_g,
            "sodium_mg": nf.sodium_mg,
            "protein_g": nf.protein_g,
        }