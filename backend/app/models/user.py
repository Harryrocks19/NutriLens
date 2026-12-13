from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKey


class User(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    preferences: Mapped["UserPreferences | None"] = relationship(  # noqa: F821
        "UserPreferences", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    goals: Mapped[list["UserGoal"]] = relationship(  # noqa: F821
        "UserGoal", back_populates="user", cascade="all, delete-orphan"
    )
    restrictions: Mapped[list["UserRestriction"]] = relationship(  # noqa: F821
        "UserRestriction", back_populates="user", cascade="all, delete-orphan"
    )
    consents: Mapped[list["Consent"]] = relationship(  # noqa: F821
        "Consent", back_populates="user", cascade="all, delete-orphan"
    )
