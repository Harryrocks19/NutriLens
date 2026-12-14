from fastapi import APIRouter, status

from app.core.dependencies import CurrentUserId, DbSession
from app.core.responses import success
from app.schemas.user import (
    GoalsUpdate,
    PreferencesUpdate,
    RestrictionsUpdate,
    UserUpdate,
)
from app.services.user_service import UserService

router = APIRouter(prefix="/me", tags=["users"])


@router.get("", summary="Get current user")
def get_me(user_id: CurrentUserId, db: DbSession):
    return success(UserService(db).get_me(user_id).model_dump())


@router.patch("", summary="Update account settings")
def update_me(body: UserUpdate, user_id: CurrentUserId, db: DbSession):
    return success(UserService(db).update_me(user_id, body).model_dump())


@router.delete("", status_code=status.HTTP_204_NO_CONTENT, summary="Delete account")
def delete_me(user_id: CurrentUserId, db: DbSession):
    UserService(db).delete_me(user_id)


@router.get("/preferences", summary="Get preferences")
def get_preferences(user_id: CurrentUserId, db: DbSession):
    return success(UserService(db).get_preferences(user_id).model_dump())


@router.put("/preferences", summary="Update preferences")
def update_preferences(body: PreferencesUpdate, user_id: CurrentUserId, db: DbSession):
    return success(UserService(db).update_preferences(user_id, body).model_dump())


@router.get("/goals", summary="Get active goals")
def get_goals(user_id: CurrentUserId, db: DbSession):
    return success([g.model_dump() for g in UserService(db).get_goals(user_id)])


@router.put("/goals", summary="Set goals")
def set_goals(body: GoalsUpdate, user_id: CurrentUserId, db: DbSession):
    return success([g.model_dump() for g in UserService(db).set_goals(user_id, body)])


@router.get("/restrictions", summary="Get restrictions")
def get_restrictions(user_id: CurrentUserId, db: DbSession):
    return success([r.model_dump() for r in UserService(db).get_restrictions(user_id)])


@router.put("/restrictions", summary="Set restrictions")
def set_restrictions(body: RestrictionsUpdate, user_id: CurrentUserId, db: DbSession):
    return success([r.model_dump() for r in UserService(db).set_restrictions(user_id, body)])
