FROM python:3.12-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN groupadd -r nutrilens && useradd -r -g nutrilens nutrilens

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Change ownership to non-root user
RUN chown -R nutrilens:nutrilens /app
USER nutrilens

EXPOSE 8080

# Production command — use $PORT (Cloud Run injects this), no --reload
# Workers reduced to 1 for Cloud Run CPU-constrained instances
# Shell form required so ${PORT} environment variable is expanded by the shell
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1
