from fastapi import APIRouter

from app.core.dependencies import CurrentUserId, DbSession
from app.core.responses import success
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


@router.post("/logout", summary="Logout (client should discard tokens)")
def logout(_user_id: CurrentUserId):
    # Stateless JWT — server-side revocation is out of scope for MVP.
    # The client discards both tokens. This endpoint exists so the Flutter
    # app has a clean contract and future token-blocklist can be added here.
    return success({"message": "Logged out."})
