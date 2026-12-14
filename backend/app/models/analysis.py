from sqlalchemy import Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKey


class MethodologyVersion(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "methodology_versions"

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    version: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    formula_config: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    effective_from: Mapped[str | None] = mapped_column(String(50), nullable=True)
    effective_to: Mapped[str | None] = mapped_column(String(50), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)

    analysis_results: Mapped[list["AnalysisResult"]] = relationship("AnalysisResult", back_populates="methodology_version")


class ModelVersion(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "model_versions"

    model_type: Mapped[str] = mapped_column(String(50), nullable=False)  # ocr | llm | scoring
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    provider: Mapped[str | None] = mapped_column(String(100), nullable=True)
    config: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    evaluation_metrics: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON


class AnalysisResult(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "analysis_results"

    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    methodology_version_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("methodology_versions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ingredient_score: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    nutrition_score: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    suitability_score: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    action_label: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)  # better_match | review | less_suitable
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    provenance: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON

    scan: Mapped["Scan"] = relationship("Scan", back_populates="analysis_results")  # noqa: F821
    methodology_version: Mapped["MethodologyVersion | None"] = relationship("MethodologyVersion", back_populates="analysis_results")
    reasons: Mapped[list["AnalysisReason"]] = relationship("AnalysisReason", back_populates="analysis_result", cascade="all, delete-orphan")


class AnalysisReason(Base, UUIDPrimaryKey):
    __tablename__ = "analysis_reasons"

    analysis_result_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("analysis_results.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reason_code: Mapped[str] = mapped_column(String(100), nullable=False)
    weight: Mapped[float | None] = mapped_column(Float, nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)

    analysis_result: Mapped["AnalysisResult"] = relationship("AnalysisResult", back_populates="reasons")


class Recommendation(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "recommendations"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_product_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    candidate_product_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rank: Mapped[int] = mapped_column(default=0, nullable=False)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    reasons: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    methodology_version_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("methodology_versions.id", ondelete="SET NULL"), nullable=True
    )


class Comparison(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "comparisons"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_a_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_b_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)


class AuditLog(Base, UUIDPrimaryKey):
    __tablename__ = "audit_logs"

    actor: Mapped[str | None] = mapped_column(String(36), nullable=True)  # user_id or "system"
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    before_ref: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON snapshot
    after_ref: Mapped[str | None] = mapped_column(Text, nullable=True)   # JSON snapshot
    timestamp: Mapped[str] = mapped_column(String(50), nullable=False)
