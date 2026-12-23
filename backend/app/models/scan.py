from sqlalchemy import Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKey


class Scan(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "scans"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True
    )
    input_type: Mapped[str] = mapped_column(String(20), nullable=False)   # barcode | image | both
    barcode: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    image_ref: Mapped[str | None] = mapped_column(String(500), nullable=True)
    ocr_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    ocr_confidence_components: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)
    raw_ocr_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    ocr_product_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    ocr_brand: Mapped[str | None] = mapped_column(String(200), nullable=True)
    ocr_nutrition_raw: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON

    analysis_results: Mapped[list["AnalysisResult"]] = relationship(  # noqa: F821
        "AnalysisResult", back_populates="scan", cascade="all, delete-orphan"
    )
    images: Mapped[list["ScanImage"]] = relationship(  # noqa: F821
        "ScanImage", back_populates="scan", cascade="all, delete-orphan"
    )


class ScanImage(Base, UUIDPrimaryKey, TimestampMixin):
    """Multiple images associated with a single scan (e.g., front + back of package)."""

    __tablename__ = "scan_images"

    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="front", index=True
    )  # front | back
    image_ref: Mapped[str] = mapped_column(String(500), nullable=False)
    image_order: Mapped[int] = mapped_column(nullable=False, default=0)

    scan: Mapped["Scan"] = relationship("Scan", back_populates="images")
