# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS frontend-build
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/index.html frontend/tsconfig.json frontend/vite.config.ts ./
COPY frontend/src ./src
COPY frontend/public ./public
RUN npm run build

FROM python:3.13-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    APP_DATABASE=/data/urjachitra.sqlite3 \
    TICKET_DIRECTORY=/data/ticket \
    BILLING_DETAILS_DIRECTORY=/data/customer_details \
    BILL_FONT_PATH=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf \
    DATA_MODE=databricks \
    COOKIE_SECURE=true \
    TZ=Asia/Kolkata
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 app && useradd --uid 10001 --gid app --no-create-home app \
    && mkdir -p /data/ticket /data/customer_details && chown -R app:app /data
COPY ec2-deployment/requirements-prod.txt ./backend/requirements-prod.txt
RUN python -m pip install --no-cache-dir -r backend/requirements-prod.txt
COPY backend/app ./backend/app
COPY backend/provision.py backend/check_databricks.py ./backend/
COPY --from=frontend-build /build/dist ./frontend/dist
COPY frontend/public/Urjachitra-transparent.png ./frontend/public/Urjachitra-transparent.png
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4).read()"]
CMD ["python", "-m", "uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers"]
