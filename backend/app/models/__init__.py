# Import all models so SQLAlchemy registers them with Base.metadata.
# Alembic's env.py imports this module to discover all tables.

from app.models.user import User  # noqa: F401
from app.models.preferences import UserPreferences  # noqa: F401
from app.models.user_goals import UserGoal, UserRestriction, Consent  # noqa: F401
from app.models.product import ProductCategory, Product, ProductAlias, ProductSource  # noqa: F401
from app.models.ingredient import (  # noqa: F401
    Ingredient, IngredientAlias, ProductIngredient,
    EvidenceSource, IngredientEvidence,
)
from app.models.nutrition import (  # noqa: F401
    NutritionFacts, LabelField, AllergenDeclaration, DateField,
)
from app.models.scan import Scan  # noqa: F401
from app.models.analysis import (  # noqa: F401
    MethodologyVersion, ModelVersion,
    AnalysisResult, AnalysisReason,
    Recommendation, Comparison, AuditLog,
)
