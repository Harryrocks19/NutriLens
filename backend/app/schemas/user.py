from pydantic import BaseModel, EmailStr


class UserRead(BaseModel):
    id: str
    email: EmailStr
    display_name: str | None
    is_active: bool
    model_config = {"from_attributes": True}


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    display_name: str | None = None


class PreferencesRead(BaseModel):
    dietary_preference: str | None
    language: str
    health_goals: list[str]
    avoid_ingredients: list[str]


class PreferencesUpdate(BaseModel):
    dietary_preference: str | None = None
    language: str | None = None
    health_goals: list[str] | None = None
    avoid_ingredients: list[str] | None = None


class GoalRead(BaseModel):
    id: str
    goal_code: str
    priority: int
    active: bool
    model_config = {"from_attributes": True}


class GoalsUpdate(BaseModel):
    goals: list[dict]  # [{goal_code, priority}]


class RestrictionRead(BaseModel):
    id: str
    restriction_type: str
    raw_value: str | None
    active: bool
    model_config = {"from_attributes": True}


class RestrictionsUpdate(BaseModel):
    restrictions: list[dict]  # [{restriction_type, raw_value}]
