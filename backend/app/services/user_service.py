import json

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.preferences import UserPreferences
from app.models.user_goals import UserGoal, UserRestriction
from app.repositories.user_repository import UserRepository
from app.schemas.user import (
    GoalRead, GoalsUpdate, PreferencesRead, PreferencesUpdate,
    RestrictionRead, RestrictionsUpdate, UserRead, UserUpdate,
)


class UserService:
    def __init__(self, db: Session):
        self.repo = UserRepository(db)
        self.db = db

    def _get_or_404(self, user_id: str):
        user = self.repo.get_by_id(user_id)
        if not user:
            raise NotFoundError("User not found.")
        return user

    def get_me(self, user_id: str) -> UserRead:
        return UserRead.model_validate(self._get_or_404(user_id))

    def update_me(self, user_id: str, data: UserUpdate) -> UserRead:
        user = self._get_or_404(user_id)
        if data.email is not None:
            user.email = data.email
        if data.display_name is not None:
            user.display_name = data.display_name
        self.db.commit()
        self.db.refresh(user)
        return UserRead.model_validate(user)

    def delete_me(self, user_id: str) -> None:
        user = self._get_or_404(user_id)
        # Cascade: delete analysis results, then scans, then user
        from app.models.scan import Scan
        from app.models.analysis import AnalysisResult
        scan_ids = [s.id for s in self.db.query(Scan.id).filter(Scan.user_id == user_id).all()]
        if scan_ids:
            self.db.query(AnalysisResult).filter(
                AnalysisResult.scan_id.in_(scan_ids)
            ).delete(synchronize_session=False)
        self.db.query(Scan).filter(Scan.user_id == user_id).delete()
        self.db.delete(user)
        self.db.commit()

    # ── Preferences ──────────────────────────────────────────
    def get_preferences(self, user_id: str) -> PreferencesRead:
        user = self._get_or_404(user_id)
        prefs = user.preferences
        if not prefs:
            return PreferencesRead(dietary_preference=None, language="en",
                                   health_goals=[], avoid_ingredients=[])
        return PreferencesRead(
            dietary_preference=prefs.dietary_preference,
            language=prefs.language,
            health_goals=json.loads(prefs.health_goals) if prefs.health_goals else [],
            avoid_ingredients=json.loads(prefs.avoid_ingredients) if prefs.avoid_ingredients else [],
        )

    def update_preferences(self, user_id: str, data: PreferencesUpdate) -> PreferencesRead:
        user = self._get_or_404(user_id)
        prefs = user.preferences
        if not prefs:
            prefs = UserPreferences(user_id=user_id)
            self.db.add(prefs)
        if data.dietary_preference is not None:
            prefs.dietary_preference = data.dietary_preference
        if data.language is not None:
            prefs.language = data.language
        if data.health_goals is not None:
            prefs.health_goals = json.dumps(data.health_goals)
        if data.avoid_ingredients is not None:
            prefs.avoid_ingredients = json.dumps(data.avoid_ingredients)
        self.db.commit()
        self.db.refresh(prefs)
        return self.get_preferences(user_id)

    # ── Goals ────────────────────────────────────────────────
    def get_goals(self, user_id: str) -> list[GoalRead]:
        self._get_or_404(user_id)
        goals = self.db.query(UserGoal).filter(
            UserGoal.user_id == user_id, UserGoal.active == True  # noqa: E712
        ).all()
        return [GoalRead.model_validate(g) for g in goals]

    def set_goals(self, user_id: str, data: GoalsUpdate) -> list[GoalRead]:
        self._get_or_404(user_id)
        # Deactivate existing
        self.db.query(UserGoal).filter(UserGoal.user_id == user_id).delete()
        for item in data.goals:
            self.db.add(UserGoal(
                user_id=user_id,
                goal_code=item.get("goal_code", ""),
                priority=item.get("priority", 0),
                active=True,
            ))
        self.db.commit()
        return self.get_goals(user_id)

    # ── Restrictions ─────────────────────────────────────────
    def get_restrictions(self, user_id: str) -> list[RestrictionRead]:
        self._get_or_404(user_id)
        items = self.db.query(UserRestriction).filter(
            UserRestriction.user_id == user_id, UserRestriction.active == True  # noqa: E712
        ).all()
        return [RestrictionRead.model_validate(r) for r in items]

    def set_restrictions(self, user_id: str, data: RestrictionsUpdate) -> list[RestrictionRead]:
        self._get_or_404(user_id)
        self.db.query(UserRestriction).filter(UserRestriction.user_id == user_id).delete()
        for item in data.restrictions:
            self.db.add(UserRestriction(
                user_id=user_id,
                restriction_type=item.get("restriction_type", "ingredient"),
                raw_value=item.get("raw_value"),
                active=True,
            ))
        self.db.commit()
        return self.get_restrictions(user_id)
