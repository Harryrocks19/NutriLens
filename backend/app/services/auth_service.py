from sqlalchemy.orm import Session

from app.core.exceptions import AuthInvalidError, ValidationError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    decode_token_full,
    hash_password,
    verify_password,
)
from app.models.token_blocklist import TokenBlocklist
from app.repositories.user_repository import UserRepository
from app.schemas.auth import TokenResponse


class AuthService:
    def __init__(self, db: Session):
        self.repo = UserRepository(db)

    def _make_tokens(self, user_id: str) -> TokenResponse:
        return TokenResponse(
            access_token=create_access_token(user_id),
            refresh_token=create_refresh_token(user_id),
        )

    def register(self, email: str, password: str) -> TokenResponse:
        if self.repo.exists_by_email(email):
            raise ValidationError("An account with this email already exists.")
        user = self.repo.create(email=email, hashed_password=hash_password(password))
        return self._make_tokens(user.id)

    def login(self, email: str, password: str) -> TokenResponse:
        user = self.repo.get_by_email(email)
        if not user or not verify_password(password, user.hashed_password):
            raise AuthInvalidError("Invalid email or password.")
        if not user.is_active:
            raise AuthInvalidError("Account is inactive.")
        return self._make_tokens(user.id)

    def refresh(self, refresh_token: str) -> TokenResponse:
        from jose import JWTError
        try:
            user_id = decode_refresh_token(refresh_token)
        except JWTError:
            raise AuthInvalidError("Invalid or expired refresh token.")
        user = self.repo.get_by_id(user_id)
        if not user or not user.is_active:
            raise AuthInvalidError("Account not found or inactive.")

        # Check refresh token blocklist
        try:
            payload = decode_token_full(refresh_token)
            refresh_jti = payload.get("jti")
        except JWTError:
            refresh_jti = None

        if refresh_jti:
            revoked = (
                self.repo.db.query(TokenBlocklist)
                .filter(TokenBlocklist.jti == refresh_jti)
                .first()
            )
            if revoked:
                raise AuthInvalidError("Token has been revoked. Please log in again.")

        return self._make_tokens(user_id)
