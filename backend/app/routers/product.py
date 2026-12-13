from fastapi import APIRouter, Query, UploadFile, File

from app.core.dependencies import CurrentUserId, DbSession
from app.core.responses import success
from app.repositories.user_repository import UserRepository
from app.schemas.product import ProductCreate, ProductUpdate, ProductSourceRead
from app.services.product_service import ProductService

router = APIRouter(prefix="/products", tags=["products"])


def _is_admin(user_id: str, db) -> bool:
    user = UserRepository(db).get_by_id(user_id)
    return user is not None and user.is_admin


@router.get("/barcode/{barcode}", summary="Lookup product by barcode")
def get_by_barcode(barcode: str, db: DbSession, user_id: CurrentUserId):
    return success(ProductService(db).get_by_barcode(barcode).model_dump())


@router.get("/search", summary="Search products by name")
def search_products(
    q: str = Query(min_length=2),
    limit: int = Query(default=20, ge=1, le=50),
    db: DbSession = None,
    user_id: CurrentUserId = None,
):
    return success([p.model_dump() for p in ProductService(db).search(q, limit=limit)])


@router.get("/{product_id}", summary="Get product by ID")
def get_product(product_id: str, db: DbSession, user_id: CurrentUserId):
    return success(ProductService(db).get_by_id(product_id).model_dump())


@router.get("/{product_id}/nutrition", summary="Get product nutrition facts")
def get_nutrition(product_id: str, db: DbSession, user_id: CurrentUserId):
    nutrition = ProductService(db).get_nutrition(product_id)
    return success(nutrition.model_dump() if nutrition else None)


@router.get("/{product_id}/ingredients", summary="Get product ingredients")
def get_ingredients(product_id: str, db: DbSession, user_id: CurrentUserId):
    items = ProductService(db).get_ingredients(product_id)
    return success([i.model_dump() for i in items])


@router.get("/{product_id}/sources", summary="Get product provenance sources")
def get_sources(product_id: str, db: DbSession, user_id: CurrentUserId):
    sources = ProductService(db).get_sources(product_id)
    return success([ProductSourceRead.model_validate(s).model_dump() for s in sources])


@router.post("", summary="Create product (admin)")
def create_product(body: ProductCreate, db: DbSession, user_id: CurrentUserId):
    return success(ProductService(db).create(body, _is_admin(user_id, db)).model_dump())


@router.patch("/{product_id}", summary="Update product (admin)")
def update_product(product_id: str, body: ProductUpdate, db: DbSession, user_id: CurrentUserId):
    return success(ProductService(db).update(product_id, body, _is_admin(user_id, db)).model_dump())
