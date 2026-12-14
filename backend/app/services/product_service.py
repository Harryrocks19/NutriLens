from sqlalchemy.orm import Session

from app.core.exceptions import (
    BarcodeInvalidError,
    ForbiddenError,
    NotFoundError,
    ProductNotFoundError,
)
from app.repositories.product_repository import ProductRepository
from app.schemas.product import (
    IngredientRead,
    NutritionRead,
    ProductCreate,
    ProductIngredientRead,
    ProductRead,
    ProductSourceRead,
    ProductUpdate,
)


def _validate_barcode(barcode: str) -> None:
    """Validate barcode format: EAN-13, EAN-8, or UPC-A with check digit."""
    if not barcode or not barcode.isdigit():
        raise BarcodeInvalidError("Barcode must contain only digits.")

    length = len(barcode)
    digits = [int(d) for d in barcode]

    if length == 13:
        # EAN-13: odd positions (1-indexed from left) ×1, even ×3, check digit is last
        total = sum(digits[i] * (1 if i % 2 == 0 else 3) for i in range(12))
        check = (10 - (total % 10)) % 10
        if check != digits[12]:
            raise BarcodeInvalidError("Invalid EAN-13 check digit.")
    elif length == 8:
        # EAN-8: odd positions ×3, even ×1, check digit is last
        total = sum(digits[i] * (3 if i % 2 == 0 else 1) for i in range(7))
        check = (10 - (total % 10)) % 10
        if check != digits[7]:
            raise BarcodeInvalidError("Invalid EAN-8 check digit.")
    elif length == 12:
        # UPC-A: odd positions ×1, even ×3, check digit is last
        total = sum(digits[i] * (1 if i % 2 == 0 else 3) for i in range(11))
        check = (10 - (total % 10)) % 10
        if check != digits[11]:
            raise BarcodeInvalidError("Invalid UPC-A check digit.")
    else:
        raise BarcodeInvalidError(
            "Barcode must be 8 (EAN-8), 12 (UPC-A), or 13 (EAN-13) digits."
        )


class ProductService:
    def __init__(self, db: Session):
        self.repo = ProductRepository(db)

    def get_by_barcode(self, barcode: str) -> ProductRead:
        _validate_barcode(barcode)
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
        if data.barcode:
            _validate_barcode(data.barcode)
            existing = self.repo.get_by_barcode(data.barcode)
            if existing:
                raise BarcodeInvalidError(
                    f"Barcode '{data.barcode}' already exists."
                )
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

    def get_sources(self, product_id: str) -> list[ProductSourceRead]:
        self.get_by_id(product_id)  # raises if not found
        sources = self.repo.get_sources(product_id)
        return [ProductSourceRead.model_validate(s) for s in sources]
