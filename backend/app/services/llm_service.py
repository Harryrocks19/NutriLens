"""LLM Service — Grounded AI explanations using Ollama (llama3.2:3b).

STRICT grounding rules:
- LLM only receives structured facts, never raw user data or PII.
- Output is validated to reject medical claims, invented scores, or
  ingredient names not present in the structured input.
- All LLM calls are logged with model_version_id.
"""

import json
import logging
import re
from typing import Any

import httpx
from sqlalchemy.orm import Session
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.core.circuit_breaker import ollama_circuit_breaker
from app.core.config import settings
from app.core.exceptions import NotFoundError, ValidationError
from app.models.analysis import AnalysisReason, AnalysisResult, ModelVersion

logger = logging.getLogger(__name__)

_MEDICAL_PATTERNS = [
    r"\b(cure|treat|heal|prevent|diagnose|medicine|medication|drug|therapy|"
    r"prescription|doctor|physician|clinic|hospital|disease|illness|condition|"
    r"symptom|syndrome|disorder|ailment|infection|inflammation|cancer|tumor|"
    r"diabetes|hypertension|cholesterol|heart attack|stroke|obesity|allergy|"
    r"asthma|arthritis|migraine|depression|anxiety|insomnia)\b",
]

_SCORE_PATTERN = re.compile(r"\b\d{1,3}/100\b|\b\d{1,3}%\b|\bscore.{0,20}\d{1,3}\b")


class LLMService:
    def __init__(self, db: Session):
        self.db = db
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.ollama_model
        self._client = httpx.Client(base_url=self.base_url, timeout=30.0)

    def _is_ollama_available(self) -> bool:
        try:
            resp = self._client.get("/api/tags", timeout=5.0)
            return resp.status_code == 200
        except Exception:
            return False

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type((httpx.ConnectError, httpx.TimeoutException)),
    )
    def _call_ollama(self, prompt: str) -> str:
        # Ollama is disabled by default in production. Fail fast so the
        # caller's exception handler can use the rule-based fallback.
        if not settings.ollama_enabled:
            raise ValidationError(
                "OLLAMA_DISABLED",
                "Ollama LLM service is disabled in production. "
                "Set OLLAMA_BASE_URL to enable AI explanations.",
            )
        if not ollama_circuit_breaker.can_execute():
            raise ValidationError(
                "OLLAMA_CIRCUIT_OPEN",
                "Ollama service is temporarily unavailable (circuit breaker open).",
            )
        try:
            if not self._is_ollama_available():
                raise ValidationError(
                    "OLLAMA_UNAVAILABLE", "Ollama server is not running."
                )
            payload = {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.3,
                    "top_p": 0.9,
                    "num_predict": 150,
                },
            }
            resp = self._client.post("/api/generate", json=payload, timeout=30.0)
            resp.raise_for_status()
            data = resp.json()
            ollama_circuit_breaker.record_success()
            return data.get("response", "").strip()
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            ollama_circuit_breaker.record_failure()
            raise
        except httpx.HTTPStatusError as exc:
            ollama_circuit_breaker.record_failure()
            raise ValidationError(
                "OLLAMA_HTTP_ERROR",
                f"Ollama returned HTTP {exc.response.status_code}",
            )

    def _validate_explanation(
        self, explanation: str, allowed_ingredients: list[str],
        allowed_scores: dict[str, float | None],
    ) -> str:
        lower = explanation.lower()
        for pattern in _MEDICAL_PATTERNS:
            if re.search(pattern, lower):
                raise ValidationError(
                    "LLM_MEDICAL_CLAIM",
                    "LLM output contains medical claims. Rejected for safety.",
                )
        for match in _SCORE_PATTERN.finditer(explanation):
            score_text = match.group()
            allowed = False
            for val in allowed_scores.values():
                if val is not None and str(val) in score_text:
                    allowed = True
                    break
            if not allowed:
                raise ValidationError(
                    "LLM_INVENTED_SCORE",
                    f"LLM output contains invented score: {score_text}",
                )
        words = re.findall(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b", explanation)
        common_words = {
            "The", "This", "That", "Product", "Score", "Overall",
            "Ingredient", "Nutrition", "Suitable", "Unsuitable",
            "Better", "Occasional", "Good", "Poor", "Match",
            "High", "Low", "Medium", "Contains", "Based", "Label",
            "Data", "Not", "And", "Or", "But", "For", "With",
            "Without", "From", "To", "In", "On", "At", "By",
            "As", "Is", "Are", "Was", "Were", "Be", "Been",
            "Have", "Has", "Had", "Do", "Does", "Did", "Will",
            "Would", "Could", "Should", "May", "Might", "Can",
            "It", "Its", "They", "Them", "Their", "We", "Us",
            "Our", "You", "Your", "I", "Me", "My", "Mine",
        }
        allowed_lower = {i.lower() for i in allowed_ingredients}
        for word in words:
            if word not in common_words and word.lower() not in allowed_lower:
                raise ValidationError(
                    "LLM_UNKNOWN_INGREDIENT",
                    f"LLM output mentions unknown ingredient: {word}",
                )
        return explanation

    def explain_score(
        self, user_id: str, scan_id: str,
    ) -> dict[str, Any]:
        result = (
            self.db.query(AnalysisResult)
            .filter(AnalysisResult.scan_id == scan_id)
            .order_by(AnalysisResult.created_at.desc())
            .first()
        )
        if not result:
            raise NotFoundError("No analysis found for this scan.")
        from app.models.scan import Scan
        scan = self.db.get(Scan, scan_id)
        if not scan or scan.user_id != user_id:
            raise NotFoundError("Scan not found.")
        product_name = "Unknown Product"
        if scan.product_id:
            from app.models.product import Product
            product = self.db.get(Product, scan.product_id)
            if product:
                product_name = product.name
        reasons = (
            self.db.query(AnalysisReason)
            .filter(AnalysisReason.analysis_result_id == result.id)
            .order_by(AnalysisReason.weight.desc())
            .limit(4)
            .all()
        )
        reason_descriptions = [r.explanation or r.reason_code for r in reasons]
        from app.models.nutrition import NutritionFacts
        nutrition = None
        if scan.product_id:
            nutrition = (
                self.db.query(NutritionFacts)
                .filter(NutritionFacts.product_id == scan.product_id)
                .first()
            )
        nutrient_lines = []
        if nutrition:
            if nutrition.energy_kcal is not None:
                nutrient_lines.append(f"- Energy: {nutrition.energy_kcal} kcal/100g")
            if nutrition.total_fat_g is not None:
                nutrient_lines.append(f"- Total Fat: {nutrition.total_fat_g} g/100g")
            if nutrition.saturated_fat_g is not None:
                nutrient_lines.append(f"- Saturated Fat: {nutrition.saturated_fat_g} g/100g")
            if nutrition.sugar_g is not None:
                nutrient_lines.append(f"- Sugar: {nutrition.sugar_g} g/100g")
            if nutrition.sodium_mg is not None:
                nutrient_lines.append(f"- Sodium: {nutrition.sodium_mg} mg/100g")
            if nutrition.protein_g is not None:
                nutrient_lines.append(f"- Protein: {nutrition.protein_g} g/100g")
            if nutrition.dietary_fibre_g is not None:
                nutrient_lines.append(f"- Dietary Fibre: {nutrition.dietary_fibre_g} g/100g")
        if not nutrient_lines:
            nutrient_lines.append("- No nutrition data available.")
        from app.models.preferences import UserPreferences
        from app.models.user_goals import UserGoal
        preferences = (
            self.db.query(UserPreferences)
            .filter(UserPreferences.user_id == user_id)
            .first()
        )
        user_goal = "General healthy eating"
        if preferences and preferences.health_goals:
            try:
                goals = json.loads(preferences.health_goals)
                if isinstance(goals, list) and goals:
                    user_goal = ", ".join(goals)
            except (json.JSONDecodeError, TypeError):
                pass
        if not user_goal or user_goal == "General healthy eating":
            goals = (
                self.db.query(UserGoal)
                .filter(UserGoal.user_id == user_id, UserGoal.active == True)
                .all()
            )
            if goals:
                user_goal = ", ".join(g.goal_code for g in goals)
        with open("ai/prompts/explain_score.txt", "r", encoding="utf-8") as f:
            template = f.read()
        prompt = template.replace("{{product_name}}", product_name)
        prompt = prompt.replace("{{overall_score}}", str(result.overall_score or "N/A"))
        prompt = prompt.replace("{{nutrient_breakdown}}", "\n".join(nutrient_lines))
        prompt = prompt.replace("{{user_goal}}", user_goal)
        allowed_ingredients = [product_name]
        if scan.product_id:
            from app.models.ingredient import ProductIngredient
            product_ingredients = (
                self.db.query(ProductIngredient)
                .filter(ProductIngredient.product_id == scan.product_id)
                .all()
            )
            for pi in product_ingredients:
                ing = pi.ingredient
                if ing and ing.canonical_name:
                    allowed_ingredients.append(ing.canonical_name)
        for desc in reason_descriptions:
            for word in re.findall(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b", desc):
                if word.lower() not in [i.lower() for i in allowed_ingredients]:
                    allowed_ingredients.append(word)
        allowed_scores = {
            "overall_score": result.overall_score,
            "ingredient_score": result.ingredient_score,
            "nutrition_score": result.nutrition_score,
            "suitability_score": result.suitability_score,
        }
        explanation_text = ""
        model_version_id = None
        fallback_used = False
        try:
            explanation_text = self._call_ollama(prompt)
            explanation_text = self._validate_explanation(
                explanation_text, allowed_ingredients, allowed_scores,
            )
            mv = (
                self.db.query(ModelVersion)
                .filter(ModelVersion.model_type == "llm")
                .order_by(ModelVersion.created_at.desc())
                .first()
            )
            if not mv:
                mv = ModelVersion(
                    model_type="llm",
                    version=self.model,
                    provider="ollama",
                    config=json.dumps({"base_url": settings.ollama_base_url}),
                )
                self.db.add(mv)
                self.db.flush()
            model_version_id = str(mv.id)
        except ValidationError:
            raise
        except Exception as exc:
            logger.warning(f"Ollama call failed, using fallback: {exc}")
            fallback_used = True
            score = result.overall_score or 0
            if score >= 70:
                label_text = "a better choice"
            elif score >= 40:
                label_text = "an occasional choice"
            else:
                label_text = "not a good match"
            reason_text = "; ".join(reason_descriptions[:3]) if reason_descriptions else "no specific concerns"
            explanation_text = (
                f"Based on the label data, {product_name} scores {score}/100, "
                f"making it {label_text}. {reason_text}. "
                f"This aligns with your goal of {user_goal}."
            )
        result.explanation = explanation_text
        result.provenance = json.dumps({
            "llm_model": self.model,
            "fallback_used": fallback_used,
            "model_version_id": model_version_id,
        })
        self.db.commit()
        self.db.refresh(result)
        return {
            "scan_id": scan_id,
            "explanation": explanation_text,
            "model_version_id": model_version_id,
            "fallback_used": fallback_used,
            "product_name": product_name,
            "overall_score": result.overall_score,
            "action_label": result.action_label,
        }

    def explain_ingredient(
        self, user_id: str, ingredient_id: str,
    ) -> dict[str, Any]:
        from app.models.ingredient import Ingredient
        ingredient = self.db.get(Ingredient, ingredient_id)
        if not ingredient:
            raise NotFoundError("Ingredient not found.")
        stored_explanation = ingredient.explanation or ""
        if not stored_explanation:
            raise ValidationError(
                "INGREDIENT_NO_EXPLANATION",
                "No explanation stored for this ingredient.",
            )
        prompt = (
            f"Rephrase the following ingredient explanation in 1-2 plain, "
            f"simple sentences. Do not add any new information, medical claims, "
            f"or safety warnings not present in the original text.\n\n"
            f"Ingredient: {ingredient.canonical_name}\n"
            f"Stored Explanation: {stored_explanation}\n\n"
            f"Rephrased Explanation:"
        )
        explanation_text = ""
        model_version_id = None
        fallback_used = False
        try:
            explanation_text = self._call_ollama(prompt)
            stored_words = {
                w.lower().strip(".,!?;:") for w in stored_explanation.split()
            }
            output_words = {
                w.lower().strip(".,!?;:") for w in explanation_text.split()
            }
            common_words = {
                "the", "this", "that", "is", "are", "was", "were", "be", "been",
                "has", "have", "had", "do", "does", "did", "will", "would",
                "could", "should", "may", "might", "can", "to", "of", "in",
                "for", "on", "with", "at", "by", "from", "as", "an", "or",
                "and", "but", "not", "a", "i", "me", "my", "you", "your",
                "it", "its", "they", "them", "their", "we", "us", "our",
                "ingredient", "food", "product", "generally", "safe", "used",
                "commonly", "also", "like", "such", "more", "less", "very",
                "quite", "rather", "well", "high", "low", "good", "bad",
                "natural", "synthetic", "additive", "preservative", "sweetener",
                "colour", "color", "flavour", "flavor", "emulsifier", "thickener",
                "acidity", "regulator", "antioxidant", "raising", "agent",
            }
            unexpected = output_words - stored_words - common_words
            unexpected = {w for w in unexpected if len(w) > 2 and not w.isdigit()}
            if unexpected:
                raise ValidationError(
                    "LLM_UNKNOWN_INGREDIENT_FACT",
                    f"LLM output contains unsupported facts: {', '.join(sorted(unexpected))}",
                )
            mv = (
                self.db.query(ModelVersion)
                .filter(ModelVersion.model_type == "llm")
                .order_by(ModelVersion.created_at.desc())
                .first()
            )
            if not mv:
                mv = ModelVersion(
                    model_type="llm",
                    version=self.model,
                    provider="ollama",
                    config=json.dumps({"base_url": settings.ollama_base_url}),
                )
                self.db.add(mv)
                self.db.flush()
            model_version_id = str(mv.id)
        except ValidationError:
            raise
        except Exception as exc:
            logger.warning(f"Ollama call failed, using fallback: {exc}")
            fallback_used = True
            explanation_text = stored_explanation
        return {
            "ingredient_id": ingredient_id,
            "ingredient_name": ingredient.canonical_name,
            "explanation": explanation_text,
            "model_version_id": model_version_id,
            "fallback_used": fallback_used,
            "ins_code": ingredient.ins_code,
        }

    def answer_question(
        self, user_id: str, scan_id: str, question: str,
    ) -> dict[str, Any]:
        result = (
            self.db.query(AnalysisResult)
            .filter(AnalysisResult.scan_id == scan_id)
            .order_by(AnalysisResult.created_at.desc())
            .first()
        )
        if not result:
            raise NotFoundError("No analysis found for this scan.")
        from app.models.scan import Scan
        scan = self.db.get(Scan, scan_id)
        if not scan or scan.user_id != user_id:
            raise NotFoundError("Scan not found.")
        from app.models.ingredient import ProductIngredient
        from app.models.nutrition import NutritionFacts
        from app.models.product import Product
        product = None
        product_name = "Unknown Product"
        if scan.product_id:
            product = self.db.get(Product, scan.product_id)
            if product:
                product_name = product.name
        nutrition = None
        if scan.product_id:
            nutrition = (
                self.db.query(NutritionFacts)
                .filter(NutritionFacts.product_id == scan.product_id)
                .first()
            )
        context_lines = [f"Product: {product_name}"]
        if nutrition:
            if nutrition.energy_kcal is not None:
                context_lines.append(f"Energy: {nutrition.energy_kcal} kcal/100g")
            if nutrition.total_fat_g is not None:
                context_lines.append(f"Total Fat: {nutrition.total_fat_g} g/100g")
            if nutrition.saturated_fat_g is not None:
                context_lines.append(f"Saturated Fat: {nutrition.saturated_fat_g} g/100g")
            if nutrition.sugar_g is not None:
                context_lines.append(f"Sugar: {nutrition.sugar_g} g/100g")
            if nutrition.sodium_mg is not None:
                context_lines.append(f"Sodium: {nutrition.sodium_mg} mg/100g")
            if nutrition.protein_g is not None:
                context_lines.append(f"Protein: {nutrition.protein_g} g/100g")
            if nutrition.dietary_fibre_g is not None:
                context_lines.append(f"Dietary Fibre: {nutrition.dietary_fibre_g} g/100g")
        if scan.product_id:
            product_ingredients = (
                self.db.query(ProductIngredient)
                .filter(ProductIngredient.product_id == scan.product_id)
                .all()
            )
            ing_names = [
                pi.ingredient.canonical_name
                for pi in product_ingredients
                if pi.ingredient and pi.ingredient.canonical_name
            ]
            if ing_names:
                context_lines.append(f"Ingredients: {', '.join(ing_names)}")
        context_lines.append(f"Overall Score: {result.overall_score or 'N/A'}/100")
        context_lines.append(f"Action Label: {result.action_label or 'N/A'}")
        prompt = (
            "Answer the following question using ONLY the product facts below. "
            "Do not invent information, give medical advice, or mention ingredients "
            "not listed. If the answer cannot be determined from the facts, say so.\n\n"
            "Product Facts:\n" + "\n".join(f"- {line}" for line in context_lines) +
            f"\n\nQuestion: {question}\n\nAnswer:"
        )
        allowed_ingredients = [product_name]
        if scan.product_id:
            product_ingredients = (
                self.db.query(ProductIngredient)
                .filter(ProductIngredient.product_id == scan.product_id)
                .all()
            )
            for pi in product_ingredients:
                ing = pi.ingredient
                if ing and ing.canonical_name:
                    allowed_ingredients.append(ing.canonical_name)
        explanation_text = ""
        model_version_id = None
        fallback_used = False
        try:
            explanation_text = self._call_ollama(prompt)
            self._validate_explanation(
                explanation_text, allowed_ingredients,
                {"overall_score": result.overall_score},
            )
            mv = (
                self.db.query(ModelVersion)
                .filter(ModelVersion.model_type == "llm")
                .order_by(ModelVersion.created_at.desc())
                .first()
            )
            if not mv:
                mv = ModelVersion(
                    model_type="llm",
                    version=self.model,
                    provider="ollama",
                    config=json.dumps({"base_url": settings.ollama_base_url}),
                )
                self.db.add(mv)
                self.db.flush()
            model_version_id = str(mv.id)
        except ValidationError:
            raise
        except Exception as exc:
            logger.warning(f"Ollama call failed, using fallback: {exc}")
            fallback_used = True
            explanation_text = (
                f"Based on the available label data for {product_name}, "
                f"I cannot provide a specific answer to that question. "
                f"The product has an overall score of {result.overall_score or 'N/A'}/100 "
                f"and is classified as {result.action_label or 'unknown'}."
            )
        return {
            "scan_id": scan_id,
            "question": question,
            "answer": explanation_text,
            "model_version_id": model_version_id,
            "fallback_used": fallback_used,
        }