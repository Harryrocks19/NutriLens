@echo off
REM NutriLens — Reset development database (DESTRUCTIVE)
REM Run from workspace root: scripts\reset_db.bat

echo [WARNING] This will destroy all data in the development database.
set /p confirm="Type YES to continue: "
if not "%confirm%"=="YES" (
    echo Aborted.
    exit /b 1
)

echo [NutriLens] Stopping services...
docker-compose down -v

echo [NutriLens] Restarting services...
docker-compose up -d

echo [NutriLens] Waiting for database...
timeout /t 8 /nobreak >nul

echo [NutriLens] Running migrations...
cd backend
call .venv\Scripts\activate.bat
alembic upgrade head
cd ..

echo [NutriLens] Database reset complete.
