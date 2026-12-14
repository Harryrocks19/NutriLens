from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKey


class ProductCategory(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "product_categories"

    parent_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("product_categories.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)

    products: Mapped[list["Product"]] = relationship("Product", back_populates="category")
    children: Mapped[list["ProductCategory"]] = relationship("ProductCategory")


class Product(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "products"

    barcode: Mapped[str | None] = mapped_column(String(50), unique=True, nullable=True, index=True)
    brand: Mapped[str | None] = mapped_column(String(200), nullable=True)
    name: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    category_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("product_categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    market: Mapped[str] = mapped_column(String(10), default="IN", nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False, index=True)

    category: Mapped["ProductCategory | None"] = relationship("ProductCategory", back_populates="products")
    aliases: Mapped[list["ProductAlias"]] = relationship("ProductAlias", back_populates="product", cascade="all, delete-orphan")
    sources: Mapped[list["ProductSource"]] = relationship("ProductSource", back_populates="product", cascade="all, delete-orphan")
    nutrition_facts: Mapped[list["NutritionFacts"]] = relationship("NutritionFacts", back_populates="product", cascade="all, delete-orphan")  # noqa: F821
    label_fields: Mapped[list["LabelField"]] = relationship("LabelField", back_populates="product", cascade="all, delete-orphan")  # noqa: F821
    allergen_declarations: Mapped[list["AllergenDeclaration"]] = relationship("AllergenDeclaration", back_populates="product", cascade="all, delete-orphan")  # noqa: F821
    date_fields: Mapped[list["DateField"]] = relationship("DateField", back_populates="product", cascade="all, delete-orphan")  # noqa: F821
    product_ingredients: Mapped[list["ProductIngredient"]] = relationship("ProductIngredient", back_populates="product", cascade="all, delete-orphan")  # noqa: F821


class ProductAlias(Base, UUIDPrimaryKey):
    __tablename__ = "product_aliases"

    product_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    alias: Mapped[str] = mapped_column(String(300), nullable=False)
    source: Mapped[str | None] = mapped_column(String(100), nullable=True)

    product: Mapped["Product"] = relationship("Product", back_populates="aliases")


class ProductSource(Base, UUIDPrimaryKey):
    __tablename__ = "product_sources"

    product_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_type: Mapped[str] = mapped_column(String(50), nullable=False)
    source_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    captured_at: Mapped[str | None] = mapped_column(String(50), nullable=True)
    verified_at: Mapped[str | None] = mapped_column(String(50), nullable=True)

    product: Mapped["Product"] = relationship("Product", back_populates="sources")
