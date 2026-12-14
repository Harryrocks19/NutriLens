from datetime import UTC, datetime, timedelta  # noqa: F401  # reserved for future token expiry calculations

from fastapi import APIRouter, Body, Request

from app.core.config import settings  # noqa: F401  # reserved for future config access
from app.core.dependencies import CurrentUserId, DbSession
from app.core.responses import success
from app.models.token_blocklist import TokenBlocklist
from app.schemas.auth import LoginRequest, RefreshRequest, RegisterRequest
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", summary="Create account")
def register(body: RegisterRequest, db: DbSession):
    token = AuthService(db).register(email=body.email, password=body.password)
    return success(token.model_dump())


@router.post("/login", summary="Login and receive access token")
def login(body: LoginRequest, db: DbSession):
    token = AuthService(db).login(email=body.email, password=body.password)
    return success(token.model_dump())


@router.post("/refresh", summary="Refresh access token")
def refresh(body: RefreshRequest, db: DbSession):
    token = AuthService(db).refresh(body.refresh_token)
    return success(token.model_dump())


@router.post("/logout", summary="Logout and revoke tokens")
def logout(
    request: Request,
    db: DbSession,
    _user_id: CurrentUserId,
    refresh_token: str | None = Body(default=None, embed=True),
):
    """Revoke the current access token and optionally a refresh token.

    Adds the token JTI(s) to the blocklist so they are immediately rejected
    on subsequent requests, even before they expire.
    """
    from app.core.security import decode_token_full

    # Revoke the access token used in this request (JTI stored on request.state)
    jti = getattr(request.state, "jti", None)
    token_type = getattr(request.state, "token_type", "access")
    token_str = getattr(request.state, "token", None)

    if jti:
        # Get expiry from the token payload (exp is a Unix timestamp)
        try:
            payload = decode_token_full(token_str) if token_str else {}
            exp_timestamp = payload.get("exp")
            expires_at = datetime.fromtimestamp(exp_timestamp, UTC) if exp_timestamp else None
        except Exception:
            expires_at = None

        # Avoid duplicate blocklist entries
        existing = db.query(TokenBlocklist).filter(TokenBlocklist.jti == jti).first()
        if not existing:
            db.add(
                TokenBlocklist(
                    jti=jti,
                    user_id=_user_id,
                    token_type=token_type,
                    expires_at=expires_at,
                )
            )

    # Optionally revoke a refresh token provided in the request body
    if refresh_token:
        try:
            refresh_payload = decode_token_full(refresh_token)
            refresh_jti = refresh_payload.get("jti")
            refresh_expires = refresh_payload.get("exp")
            refresh_user = refresh_payload.get("sub")

            if refresh_jti:
                existing = (
                    db.query(TokenBlocklist)
                    .filter(TokenBlocklist.jti == refresh_jti)
                    .first()
                )
                if not existing:
                    refresh_expires_dt = (
                        datetime.fromtimestamp(refresh_expires, UTC)
                        if refresh_expires
                        else None
                    )
                    db.add(
                        TokenBlocklist(
                            jti=refresh_jti,
                            user_id=refresh_user or _user_id,
                            token_type="refresh",  # noqa: S106  # token type label, not a password
                            expires_at=refresh_expires_dt,
                        )
                    )
        except Exception:
            # Invalid refresh token — ignore, client should discard it anyway
            pass

    db.commit()
    return success({"message": "Logged out. All tokens revoked."})
