# NutriLens

An Android application that scans food product labels using OCR, scores their nutritional value against your personal health profile, and explains the results in plain language using a local LLM.

---

## Stack

| Layer | Technology |
|-------|-----------|
| Mobile | Flutter 3.41.7 / Dart 3.11.5 (Android only) |
| Backend | Python 3.12 / FastAPI / Uvicorn |
| Database | PostgreSQL 18 / SQLAlchemy 2 / Alembic |
| AI / LLM | Ollama (llama3.2:3b) |
| OCR | Tesseract via pytesseract |
| Infrastructure | Docker / Docker Compose |

---

## Repository Structure

```
NutriLens/
├── mobile/          Flutter Android application
├── backend/         FastAPI REST API
├── database/        Schema docs and seed data
├── ai/              Prompt templates and model configs
├── infrastructure/  Docker, Postgres init scripts
├── scripts/         Developer utility scripts
└── docs/            Architecture, API, and dev docs
```

---

## Quick Start

### Prerequisites

- Flutter 3.41.7+
- Python 3.12+
- Docker & Docker Compose
- Android Studio with Pixel 6 AVD configured
- Ollama with `llama3.2:3b` pulled

### 1. Clone and configure environment

```bash
git clone <repo-url>
cd NutriLens
cp .env.example .env
# Edit .env — set POSTGRES_PASSWORD and SECRET_KEY
```

### 2. Start backend services

```bash
docker-compose up -d
```

### 3. Run database migrations

```bash
cd backend
call .venv\Scripts\activate.bat      # Windows
alembic upgrade head
```

### 4. Run the Flutter app

```bash
cd mobile
flutter pub get
flutter run
```

---

## Development

### Backend (FastAPI)

```bash
cd backend
call .venv\Scripts\activate.bat
uvicorn app.main:app --reload
```

API docs available at `http://localhost:8000/docs`

### Database migrations

```bash
cd backend
alembic revision --autogenerate -m "description"
alembic upgrade head
```

### Ollama (LLM)

```bash
ollama serve
ollama run llama3.2:3b
```

---

## Documentation

All specification documents are in `docs/specs/`.  
Development reports are in `docs/development/`.

---

## License

Private — NutriLens project. All rights reserved.
