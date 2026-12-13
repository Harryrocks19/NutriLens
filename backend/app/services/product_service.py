from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, BarcodeInvalidError, ProductNotFoundError, ForbiddenError
from app.repositories.product_repository import ProductRepository
from app.schemas.product import ProductCreate, ProductRead, ProductUpdate, NutritionRead, ProductIngredientRead, IngredientRead


class ProductService:
    def __init__(self, db: Session):
        self.repo = ProductRepository(db)

    def get_by_barcode(self, barcode: str) -> ProductRead:
        if not barcode or len(barcode) < 4:
            raise BarcodeInvalidError("Barcode must be at least 4 characters.")
        product = self.repo.get_by_barcode(barcode)
        if not product:
            raise ProductNotFoundError(f"No product found for barcode '{barcode}'.")
        return ProductRead.model_validate(product)

    def get_by_id(self, product_id: str) -> ProductRead:
        product = self.repo.get_by_id(product_id)
        if not product:
            raise NotFoundError("Product not found.")
        return ProductRead.model_validate(product)

    def search(self, q: str, limit: int = 20) -> list[ProductRead]:
        products = self.repo.search(q, limit=limit)
        return [ProductRead.model_validate(p) for p in products]

    def create(self, data: ProductCreate, is_admin: bool) -> ProductRead:
        if not is_admin:
            raise ForbiddenError("Admin access required.")
        product = self.repo.create(
            barcode=data.barcode,
            brand=data.brand,
            name=data.name,
            category_id=data.category_id,
            market=data.market,
        )
        return ProductRead.model_validate(product)

    def update(self, product_id: str, data: ProductUpdate, is_admin: bool) -> ProductRead:
        if not is_admin:
            raise ForbiddenError("Admin access required.")
        product = self.repo.get_by_id(product_id)
        if not product:
            raise NotFoundError("Product not found.")
        product = self.repo.update(product, **data.model_dump(exclude_none=True))
        return ProductRead.model_validate(product)

    def get_nutrition(self, product_id: str) -> NutritionRead | None:
        self.get_by_id(product_id)  # raises if not found
        nutrition = self.repo.get_nutrition(product_id)
        if not nutrition:
            return None
        return NutritionRead.model_validate(nutrition)

    def get_ingredients(self, product_id: str) -> list[ProductIngredientRead]:
        product = self.repo.get_by_id(product_id)
        if not product:
            raise NotFoundError("Product not found.")
        return [
            ProductIngredientRead(
                ingredient=IngredientRead.model_validate(pi.ingredient),
                raw_text=pi.raw_text,
                position=pi.position,
                confidence=pi.confidence,
            )
            for pi in product.product_ingredients
        ]
