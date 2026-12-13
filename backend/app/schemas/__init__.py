from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse  # noqa: F401
from app.schemas.user import (  # noqa: F401
    UserRead, UserUpdate, PreferencesRead, PreferencesUpdate,
    GoalRead, GoalsUpdate, RestrictionRead, RestrictionsUpdate,
)
from app.schemas.scan import ScanCreate, ScanRead, ExtractedFieldsUpdate, AnalysisRead  # noqa: F401
from app.schemas.product import ProductRead, ProductCreate, ProductUpdate, NutritionRead  # noqa: F401
from app.schemas.common import HealthSchema  # noqa: F401
