from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse  # noqa: F401
from app.schemas.common import HealthSchema  # noqa: F401
from app.schemas.product import NutritionRead, ProductCreate, ProductRead, ProductUpdate  # noqa: F401
from app.schemas.scan import AnalysisRead, ExtractedFieldsUpdate, ScanCreate, ScanRead  # noqa: F401
from app.schemas.user import (  # noqa: F401
    GoalRead,
    GoalsUpdate,
    PreferencesRead,
    PreferencesUpdate,
    RestrictionRead,
    RestrictionsUpdate,
    UserRead,
    UserUpdate,
)
