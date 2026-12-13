from fastapi import APIRouter, Query

from app.core.dependencies import CurrentUserId, DbSession
from app.core.responses import success
from app.services.recommendation_service import ComparisonService, RecommendationService

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.get("", summary="Get ranked alternative products for a source product")
def get_recommendations(
    product_id: str = Query(..., description="Source product ID"),
    limit: int = Query(default=5, ge=1, le=20),
    user_id: CurrentUserId = None,
    db: DbSession = None,
):
    return success(
        RecommendationService(db).get_recommendations(user_id, product_id, limit=limit)
    )


@router.post("/compare", summary="Compare exactly 2 products under user profile")
def compare_products(
    product_a_id: str,
    product_b_id: str,
    user_id: CurrentUserId,
    db: DbSession,
):
    return success(
        RecommendationService(db).compare_products(user_id, product_a_id, product_b_id)
    )


@router.get("/history", summary="Get user's comparison history")
def get_comparison_history(
    user_id: CurrentUserId,
    db: DbSession,
    limit: int = Query(default=20, ge=1, le=100),
):
    return success(ComparisonService(db).get_user_comparisons(user_id, limit=limit))


@router.get("/history/{comparison_id}", summary="Get full comparison detail")
def get_comparison_detail(
    comparison_id: str,
    user_id: CurrentUserId,
    db: DbSession,
):
    return success(ComparisonService(db).get_comparison_detail(user_id, comparison_id))