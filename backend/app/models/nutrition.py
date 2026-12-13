from sqlalchemy import Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKey


class NutritionFacts(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "nutrition_facts"

    product_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    serving_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    serving_unit: Mapped[str | None] = mapped_column(String(20), nullable=True)
    energy_kcal: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_fat_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    saturated_fat_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    trans_fat_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_carbs_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    sugar_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    added_sugar_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    dietary_fibre_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    protein_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    sodium_mg: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str | None] = mapped_column(String(50), nullable=True)  # ocr | manual | barcode_db

    product: Mapped["Product"] = relationship("Product", back_populates="nutrition_facts")  # noqa: F821


class LabelField(Base, UUIDPrimaryKey):
    __tablename__ = "label_fields"

    product_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field_type: Mapped[str] = mapped_column(String(50), nullable=False)  # brand | name | fssai | veg_nonveg | etc.
    raw_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    normalized_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(20), nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str | None] = mapped_column(String(50), nullable=True)

    product: Mapped["Product"] = relationship("Product", back_populates="label_fields")  # noqa: F821


class AllergenDeclaration(Base, UUIDPrimaryKey):
    __tablename__ = "allergen_declarations"

    product_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    declared_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    normalized_category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    source: Mapped[str | None] = mapped_column(String(50), nullable=True)

    product: Mapped["Product"] = relationship("Product", back_populates="allergen_declarations")  # noqa: F821


class DateField(Base, UUIDPrimaryKey):
    __tablename__ = "date_fields"

    product_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field_type: Mapped[str] = mapped_column(String(30), nullable=False)  # mfg_date | exp_date | best_before
    raw_text: Mapped[str | None] = mapped_column(String(100), nullable=True)
    parsed_date: Mapped[str | None] = mapped_column(String(30), nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    product: Mapped["Product"] = relationship("Product", back_populates="date_fields")  # noqa: F821
