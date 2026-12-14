# 1) build the Next.js frontend into static files
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend .
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

# 2) Python API that also serves the built UI and product images
FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt "psycopg[binary]"
COPY backend backend
COPY frontend/public/static/img frontend/public/static/img
COPY --from=web /web/out frontend/out
ENV SEED_DEMO_DATA=0 PYTHONUNBUFFERED=1
WORKDIR /app/backend
RUN useradd --no-create-home app
USER app
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
