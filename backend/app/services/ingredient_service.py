"""Ingredient Intelligence Service — normalizer, search, and detail lookups."""

import re
from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.ingredient import Ingredient, IngredientAlias, ProductIngredient
from app.models.scan import Scan


class IngredientNormalizerService:
    """Normalizes raw OCR ingredient strings against the ingredient knowledge base."""

    def __init__(self, db: Session):
        self.db = db

    def normalize(self, raw_text: str) -> list[dict[str, Any]]:
        if not raw_text or not raw_text.strip():
            return []

        tokens = [t.strip() for t in re.split(r"[,;]|(?:\s+and\s+)", raw_text) if t.strip()]

        results: list[dict[str, Any]] = []
        for token in tokens:
            match = self._match_token(token)
            results.append(match)

        return results

    def _match_token(self, token: str) -> dict[str, Any]:
        exact = (
            self.db.query(Ingredient)
            .filter(func.lower(Ingredient.canonical_name) == token.lower())
            .first()
        )
        if exact:
            return {
                "raw_text": token,
                "matched_ingredient_id": exact.id,
                "confidence": 1.0,
                "match_type": "exact",
            }

        alias = (
            self.db.query(IngredientAlias)
            .join(Ingredient)
            .filter(func.lower(IngredientAlias.alias) == token.lower())
            .first()
        )
        if alias:
            return {
                "raw_text": token,
                "matched_ingredient_id": alias.ingredient_id,
                "confidence": 0.95,
                "match_type": "alias_exact",
            }

        try:
            similarity = func.similarity(token, Ingredient.canonical_name)
            best = (
                self.db.query(Ingredient, similarity.label("sim"))
                .filter(similarity > 0.3)
                .order_by(similarity.desc())
                .first()
            )
            if best:
                ingredient, sim = best
                return {
                    "raw_text": token,
                    "matched_ingredient_id": ingredient.id,
                    "confidence": round(float(sim), 3),
                    "match_type": "fuzzy",
                }
        except Exception:
            pass

        like_match = (
            self.db.query(Ingredient)
            .filter(Ingredient.canonical_name.ilike(f"%{token}%"))
            .first()
        )
        if like_match:
            return {
                "raw_text": token,
                "matched_ingredient_id": like_match.id,
                "confidence": 0.7,
                "match_type": "partial",
            }

        return {
            "raw_text": token,
            "matched_ingredient_id": None,
            "confidence": 0.0,
            "match_type": "unmatched",
        }


class IngredientService:
    def __init__(self, db: Session):
        self.db = db
        self.normalizer = IngredientNormalizerService(db)

    def get_ingredient(self, ingredient_id: str) -> dict[str, Any]:
        ingredient = self.db.get(Ingredient, ingredient_id)
        if not ingredient:
            raise NotFoundError("Ingredient not found.")

        aliases = [
            {"alias": a.alias, "language": a.language, "source": a.source}
            for a in ingredient.aliases
        ]

        evidence = []
        for ev in ingredient.evidence:
            evidence.append(
                {
                    "claim_type": ev.claim_type,
                    "notes": ev.notes,
                    "source": {
                        "title": ev.evidence_source.title,
                        "publisher": ev.evidence_source.publisher,
                        "source_type": ev.evidence_source.source_type,
                        "evidence_level": ev.evidence_source.evidence_level,
                    },
                }
            )

        return {
            "id": ingredient.id,
            "canonical_name": ingredient.canonical_name,
            "type": ingredient.type,
            "function": ingredient.function,
            "ins_code": ingredient.ins_code,
            "explanation": ingredient.explanation,
            "status": ingredient.status,
            "aliases": aliases,
            "evidence": evidence,
        }

    def search_ingredients(self, q: str, limit: int = 20) -> list[dict[str, Any]]:
        results = (
            self.db.query(Ingredient)
            .filter(Ingredient.canonical_name.ilike(f"%{q}%"))
            .limit(limit)
            .all()
        )

        alias_results = (
            self.db.query(Ingredient)
            .join(IngredientAlias)
            .filter(IngredientAlias.alias.ilike(f"%{q}%"))
            .limit(limit)
            .all()
        )

        seen = {r.id for r in results}
        for r in alias_results:
            if r.id not in seen:
                results.append(r)
                seen.add(r.id)

        return [
            {
                "id": r.id,
                "canonical_name": r.canonical_name,
                "type": r.type,
                "function": r.function,
                "ins_code": r.ins_code,
                "explanation": r.explanation,
            }
            for r in results[:limit]
        ]

    def normalize_scan_ingredients(
        self, user_id: str, scan_id: str
    ) -> dict[str, Any]:
        scan = self.db.get(Scan, scan_id)
        if not scan or scan.user_id != user_id:
            raise NotFoundError("Scan not found.")

        if not scan.raw_ocr_text:
            raise NotFoundError("Scan has no OCR text to normalize.")
        if not scan or scan.user_id != user_id:
            raise NotFoundError("Scan not found.")

        if not scan.raw_ocr_text:
            raise NotFoundError("Scan has no OCR text to normalize.")

        matches = self.normalizer.normalize(scan.raw_ocr_text)

        return {
            "scan_id": scan_id,
            "raw_text": scan.raw_ocr_text,
            "matches": matches,
        }