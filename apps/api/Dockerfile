FROM ghcr.io/astral-sh/uv:0.12.21 AS uv
FROM python:3.13-slim AS build

COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY apps/api/pyproject.toml apps/api/pyproject.toml
RUN uv sync --locked --no-dev --package homepedia-api --no-install-workspace

COPY apps/api/src apps/api/src
RUN uv sync --locked --no-dev --package homepedia-api --no-editable

FROM python:3.13-slim

WORKDIR /app
COPY --from=build /app/.venv .venv
COPY scripts/ingestion/ scripts/ingestion/
ENV HOMEPEDIA_BRONZE_DIR=/app/scripts/ingestion
USER 65534:65534
CMD ["sh", "-c", "exec /app/.venv/bin/uvicorn homepedia_api.main:create_configured_app --factory --host 0.0.0.0 --port \"${PORT:-8000}\""]
