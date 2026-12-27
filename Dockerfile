# ================================================================
# KALAM KAVALAN — Production Single-Container Build (Railway)
# Stage 1: Build React + TypeScript + Vite Frontend
# Stage 2: Serve FastAPI API, WebSockets, and Built SPA
# ================================================================
FROM node:22-alpine AS frontend-builder

WORKDIR /build/frontend
COPY frontend/package*.json ./
RUN npm ci

COPY frontend ./
RUN npm run build

FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PORT=8000

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-tam \
    tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend /app/backend
COPY agents /app/agents
COPY ml /app/ml
COPY datasets /app/datasets
COPY migrations /app/migrations
COPY database /app/database
COPY --from=frontend-builder /build/frontend/dist /app/static

RUN mkdir -p /app/uploads /app/generated_reports /app/database

EXPOSE 8000

CMD ["sh", "-c", "python -m uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
