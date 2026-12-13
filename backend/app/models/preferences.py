from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKey


class UserPreferences(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "user_preferences"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    dietary_preference: Mapped[str | None] = mapped_column(String(50), nullable=True)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    health_goals: Mapped[str | None] = mapped_column(Text, nullable=True)   # JSON array stored as text
    avoid_ingredients: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array stored as text

    user: Mapped["User"] = relationship("User", back_populates="preferences")  # noqa: F821
