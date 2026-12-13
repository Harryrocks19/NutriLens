from fastapi import APIRouter, Query

from app.core.dependencies import CurrentUserId, DbSession
from app.core.responses import success
from app.services.llm_service import LLMService

router = APIRouter(prefix="/explanations", tags=["explanations"])


@router.post("/product", summary="Generate AI explanation for an analysis result")
def explain_product(
    scan_id: str = Query(..., description="Scan ID"),
    user_id: CurrentUserId = None,
    db: DbSession = None,
):
    return success(LLMService(db).explain_score(user_id, scan_id))


@router.post("/ingredient", summary="Explain a single ingredient")
def explain_ingredient(
    ingredient_id: str = Query(..., description="Ingredient ID"),
    user_id: CurrentUserId = None,
    db: DbSession = None,
):
    return success(LLMService(db).explain_ingredient(user_id, ingredient_id))


@router.post("/question", summary="Answer a follow-up question grounded in product facts")
def answer_question(
    scan_id: str = Query(..., description="Scan ID"),
    question: str = Query(..., description="Follow-up question"),
    user_id: CurrentUserId = None,
    db: DbSession = None,
):
    return success(LLMService(db).answer_question(user_id, scan_id, question))