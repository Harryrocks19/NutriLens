from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.token_blocklist import TokenBlocklist

# ── Database ─────────────────────────────────────────────────
DbSession = Annotated[Session, Depends(get_db)]

# ── Auth ─────────────────────────────────────────────────────
_bearer = HTTPBearer(auto_error=False)


def get_current_user_id(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    db: DbSession,
) -> str:
    """Extract and validate JWT; return user_id string.

    Also checks the token blocklist — revoked tokens are rejected immediately.
    Stores the token JTI on request.state for use by logout and other endpoints.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "AUTH_REQUIRED", "message": "Authentication required."},
        )
    try:
        user_id = decode_access_token(credentials.credentials)
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "AUTH_INVALID", "message": "Invalid or expired token."},
        )

    # Check token blocklist (revoked tokens)
    try:
        from app.core.security import decode_token_full

        payload = decode_token_full(credentials.credentials)
        jti = payload.get("jti")
        token_type = payload.get("type", "access")
    except JWTError:
        # If we can't decode the JTI but the token passed decode_access_token,
        # something is inconsistent — reject to be safe.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "AUTH_INVALID", "message": "Invalid token payload."},
        )

    # Store JTI on request state for logout and other endpoints
    request.state.jti = jti
    request.state.token_type = token_type
    request.state.token = credentials.credentials

    # Check if this JTI has been revoked
    revoked = (
        db.query(TokenBlocklist)
        .filter(TokenBlocklist.jti == jti)
        .first()
    )
    if revoked:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "TOKEN_REVOKED",
                "message": "Token has been revoked. Please log in again.",
            },
        )

    return user_id


CurrentUserId = Annotated[str, Depends(get_current_user_id)]
