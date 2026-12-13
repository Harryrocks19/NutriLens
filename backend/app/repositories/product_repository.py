from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.nutrition import NutritionFacts


class ProductRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, product_id: str) -> Product | None:
        return self.db.get(Product, product_id)

    def get_by_barcode(self, barcode: str) -> Product | None:
        return self.db.query(Product).filter(Product.barcode == barcode).first()

    def search(self, q: str, limit: int = 20) -> list[Product]:
        return (
            self.db.query(Product)
            .filter(Product.name.ilike(f"%{q}%"))
            .limit(limit)
            .all()
        )

    def create(self, **kwargs) -> Product:
        product = Product(**kwargs)
        self.db.add(product)
        self.db.commit()
        self.db.refresh(product)
        return product

    def update(self, product: Product, **kwargs) -> Product:
        for k, v in kwargs.items():
            if v is not None:
                setattr(product, k, v)
        self.db.commit()
        self.db.refresh(product)
        return product

    def get_nutrition(self, product_id: str) -> NutritionFacts | None:
        return (
            self.db.query(NutritionFacts)
            .filter(NutritionFacts.product_id == product_id)
            .first()
        )

    def get_sources(self, product_id: str) -> list:
        from app.models.product import ProductSource

        return (
            self.db.query(ProductSource)
            .filter(ProductSource.product_id == product_id)
            .all()
        )
