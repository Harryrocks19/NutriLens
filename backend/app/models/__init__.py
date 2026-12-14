# Import all models so SQLAlchemy registers them with Base.metadata.
# Alembic's env.py imports this module to discover all tables.

from app.models.analysis import (  # noqa: F401
    AnalysisReason,
    AnalysisResult,
    AuditLog,
    Comparison,
    MethodologyVersion,
    ModelVersion,
    Recommendation,
)
from app.models.ingredient import (  # noqa: F401
    EvidenceSource,
    Ingredient,
    IngredientAlias,
    IngredientEvidence,
    ProductIngredient,
)
from app.models.nutrition import (  # noqa: F401
    AllergenDeclaration,
    DateField,
    LabelField,
    NutritionFacts,
)
from app.models.preferences import UserPreferences  # noqa: F401
from app.models.product import Product, ProductAlias, ProductCategory, ProductSource  # noqa: F401
from app.models.scan import Scan  # noqa: F401
from app.models.token_blocklist import TokenBlocklist  # noqa: F401
from app.models.user import User  # noqa: F401
from app.models.user_goals import Consent, UserGoal, UserRestriction  # noqa: F401
