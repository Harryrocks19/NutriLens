FROM python:3.12-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    libpq-dev \
    libgl1 \
    libglib2.0-0 \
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

# Production command — run entrypoint script via /bin/sh so migrations run
# before FastAPI starts. No chmod needed; the script is invoked explicitly
# through the shell interpreter, which also expands ${PORT} and other env vars.
COPY entrypoint.sh .
CMD ["/bin/sh", "./entrypoint.sh"]
