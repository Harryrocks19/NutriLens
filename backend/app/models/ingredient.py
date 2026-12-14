from sqlalchemy import Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKey


class Ingredient(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "ingredients"

    canonical_name: Mapped[str] = mapped_column(String(300), unique=True, nullable=False, index=True)
    type: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)       # additive | natural | synthetic
    function: Mapped[str | None] = mapped_column(String(100), nullable=True)  # preservative | emulsifier | etc.
    ins_code: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)   # INS/E number
    reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False, index=True)

    aliases: Mapped[list["IngredientAlias"]] = relationship("IngredientAlias", back_populates="ingredient", cascade="all, delete-orphan")
    product_ingredients: Mapped[list["ProductIngredient"]] = relationship("ProductIngredient", back_populates="ingredient")
    evidence: Mapped[list["IngredientEvidence"]] = relationship("IngredientEvidence", back_populates="ingredient", cascade="all, delete-orphan")


class IngredientAlias(Base, UUIDPrimaryKey):
    __tablename__ = "ingredient_aliases"

    ingredient_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    alias: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    source: Mapped[str | None] = mapped_column(String(100), nullable=True)

    ingredient: Mapped["Ingredient"] = relationship("Ingredient", back_populates="aliases")


class ProductIngredient(Base, UUIDPrimaryKey):
    __tablename__ = "product_ingredients"

    product_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ingredient_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ingredients.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    position: Mapped[int | None] = mapped_column(nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    product: Mapped["Product"] = relationship("Product", back_populates="product_ingredients")  # noqa: F821
    ingredient: Mapped["Ingredient"] = relationship("Ingredient", back_populates="product_ingredients")


class EvidenceSource(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "evidence_sources"

    title: Mapped[str] = mapped_column(String(300), nullable=False)
    publisher: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source_type: Mapped[str] = mapped_column(String(50), nullable=False)  # regulatory | study | fssai | who
    reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    retrieved_at: Mapped[str | None] = mapped_column(String(50), nullable=True)
    evidence_level: Mapped[str | None] = mapped_column(String(20), nullable=True)  # high | medium | low

    ingredient_evidence: Mapped[list["IngredientEvidence"]] = relationship("IngredientEvidence", back_populates="evidence_source", cascade="all, delete-orphan")


class IngredientEvidence(Base, UUIDPrimaryKey):
    __tablename__ = "ingredient_evidence"

    ingredient_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evidence_source_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("evidence_sources.id", ondelete="CASCADE"), nullable=False, index=True
    )
    claim_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    ingredient: Mapped["Ingredient"] = relationship("Ingredient", back_populates="evidence")
    evidence_source: Mapped["EvidenceSource"] = relationship("EvidenceSource", back_populates="ingredient_evidence")
