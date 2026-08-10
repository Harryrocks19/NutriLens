# NutriLens — Database

Managed by SQLAlchemy ORM (models in `backend/app/models/`) and Alembic migrations (`backend/alembic/`).

## Migrations

```bash
cd backend
alembic revision --autogenerate -m "description"
alembic upgrade head
alembic downgrade -1
```

## Schema overview

Defined in `NutriLens_Database_Data_Model_Specification_v1.0.pdf`.

Tables to be created in Phase 2+:
- `users`
- `user_profiles`
- `scans`
- `nutrition_facts`
- `scan_scores`
