@echo off
REM NutriLens — Start development environment
REM Run from the workspace root: scripts\start_dev.bat

echo [NutriLens] Starting Docker services...
docker-compose up -d

echo [NutriLens] Waiting for database to be ready...
timeout /t 5 /nobreak >nul

echo [NutriLens] Running database migrations...
cd backend
call .venv\Scripts\activate.bat
alembic upgrade head
cd ..

echo [NutriLens] Dev environment ready.
echo   API:      http://localhost:8000
echo   API docs: http://localhost:8000/docs
echo   DB:       localhost:5432
