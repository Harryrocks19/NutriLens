-- NutriLens database initialisation
-- Runs once when the PostgreSQL Docker container is first created.

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";
