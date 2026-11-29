FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install OCR (English + Tamil) and PDF/image system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-tam \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Build context is medras-app/ (per compose.yaml)
COPY intelligence /app/intelligence
COPY vision_engine /app/vision_engine
COPY backend/pyproject.toml /app/backend/pyproject.toml
COPY backend/app /app/backend/app

RUN python -m pip install --upgrade pip setuptools wheel \
    && pip install --no-cache-dir --no-deps /app/intelligence \
    && pip install --no-cache-dir /app/vision_engine \
    && pip install --no-cache-dir /app/backend

RUN mkdir -p /app/medras_data/uploads /app/medras_data/index

WORKDIR /app/backend
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
