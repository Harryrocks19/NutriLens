"""Token blocklist for JWT revocation (logout, password change, etc.)."""

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKey


class TokenBlocklist(Base, UUIDPrimaryKey, TimestampMixin):
    """Revoked JWT tokens (by JTI) with expiry for automatic cleanup."""

    __tablename__ = "token_blocklist"

    jti: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    user_id: Mapped[str | None] = mapped_column(
        String(36), nullable=True, index=True
    )
    token_type: Mapped[str] = mapped_column(String(20), nullable=False)  # access | refresh
    expires_at: Mapped[str] = mapped_column(DateTime(timezone=True), nullable=False)

    def is_expired(self) -> bool:
        from datetime import UTC, datetime
        return datetime.now(UTC) > self.expires_at