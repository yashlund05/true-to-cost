# ==============================================================================
# True-To-Cost — Single Deployable Multi-Stage Dockerfile (Cloud Run)
# Stage 1: Build React/Vite frontend into frontend/dist
# Stage 2: Python slim runtime running FastAPI and serving frontend/dist
#
# Target Cloud Run profile:
#   min-instances=1, max-instances=1 (required while STORAGE_MODE=memory),
#   cpu=2, memory=1Gi, timeout=120s, port=8080
#
# Storage scaling warning:
#   STORAGE_MODE defaults to "memory" when unset, so cases and sessions live
#   per container instance. Deploy with --max-instances=1 while using memory
#   storage. Before scaling out (--max-instances > 1), switch to a verified
#   shared backend (STORAGE_MODE=firestore_gcs with GCS_BUCKET and
#   FIRESTORE_DATABASE) after resolving QA-01 and QA-02 in
#   docs/phase-reports/PHASE_09_INDEPENDENT_AUDIT.md.
#
# Repository layout:
#   - frontend/package.json, frontend/package-lock.json, frontend/src/...
#   - backend/requirements.txt, backend/app/main.py, backend/app/prompts/...
#   - data/synthetic/... (retained for /api/sample demo fallback)
# ==============================================================================

# ------------------------------------------------------------------------------
# Stage 1: Frontend Builder
# ------------------------------------------------------------------------------
FROM node:22-alpine AS frontend-builder

WORKDIR /build/frontend

# Install dependencies using lockfile for reproducible builds
COPY frontend/package.json frontend/package-lock.json* ./
RUN if [ -f package-lock.json ]; then npm ci; else npm install; fi

# Copy frontend source and build static production bundle
COPY frontend/ ./
RUN npm run build

# ------------------------------------------------------------------------------
# Stage 2: Backend Runtime (FastAPI + Static SPA)
# ------------------------------------------------------------------------------
FROM python:3.12-slim AS runtime

# Runtime environment defaults
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8080 \
    APP_ENV=production \
    STORAGE_MODE=memory \
    STATIC_DIR=/app/frontend/dist \
    SYNTHETIC_DATA_DIR=/app/data/synthetic

WORKDIR /app

# Create a dedicated non-root user and group (least privilege)
RUN groupadd --system --gid 10001 appgroup \
    && useradd --system --uid 10001 --gid appgroup --home-dir /app --no-create-home --shell /usr/sbin/nologin appuser

# Install Python runtime dependencies first for optimal layer caching
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# Optional production GCP dependencies (Firestore + Cloud Storage)
# Default INSTALL_GCP=false keeps local-mode image lean; use --build-arg INSTALL_GCP=true for GCP builds.
ARG INSTALL_GCP=false
COPY backend/requirements-gcp.txt /app/backend/requirements-gcp.txt
RUN if [ "$INSTALL_GCP" = "true" ]; then \
        pip install --no-cache-dir -r /app/backend/requirements-gcp.txt; \
    else \
        echo "Skipping optional GCP dependencies (INSTALL_GCP=$INSTALL_GCP)"; \
    fi

# Copy backend application code and prompt templates
COPY --chown=appuser:appgroup backend/ /app/backend/

# Retain synthetic demo fixtures so POST /api/sample works in Cloud Run
COPY --chown=appuser:appgroup data/synthetic/ /app/data/synthetic/

# Copy compiled frontend static assets from builder stage
COPY --chown=appuser:appgroup --from=frontend-builder /build/frontend/dist /app/frontend/dist

# Switch to non-root user before exposing or running the server
USER appuser:appgroup

EXPOSE 8080

# Container healthcheck hitting the frozen GET /api/health endpoint
# Uses Python stdlib urllib so no extra OS packages (curl/wget) are required.
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os, urllib.request; port = os.environ.get('PORT', '8080'); urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health', timeout=3).read()" || exit 1

# Cloud Run injects $PORT (defaults to 8080).
# --workers 1 keeps in-process memory predictable and avoids duplicate startup overhead.
CMD ["sh", "-c", "exec uvicorn app.main:app --app-dir /app/backend --host 0.0.0.0 --port ${PORT:-8080} --workers 1 --proxy-headers --forwarded-allow-ips='*'"]
