from fastapi import APIRouter, Query

from app.core.dependencies import CurrentUserId, DbSession
from app.core.responses import success
from app.services.ingredient_service import IngredientService

router = APIRouter(prefix="/ingredients", tags=["ingredients"])


@router.get("/search", summary="Search ingredients by name or alias")
def search_ingredients(
    q: str = Query(min_length=2),
    limit: int = Query(default=20, ge=1, le=50),
    db: DbSession = None,
):
    return success(IngredientService(db).search_ingredients(q, limit=limit))


@router.get("/{ingredient_id}", summary="Get ingredient detail with evidence")
def get_ingredient(ingredient_id: str, db: DbSession):
    return success(IngredientService(db).get_ingredient(ingredient_id))


@router.post("/scans/{scan_id}/normalize-ingredients", summary="Normalize scan OCR ingredients")
def normalize_scan_ingredients(
    scan_id: str,
    user_id: CurrentUserId,
    db: DbSession,
):
    return success(IngredientService(db).normalize_scan_ingredients(user_id, scan_id))