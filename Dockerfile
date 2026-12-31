# Three stages: only the last one goes to the server, without the building tools.

# 1. Build the web
FROM node:26-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web ./
RUN npm run build

# 2. Install the Python packages and shrink the models
FROM python:3.12-slim AS python
COPY --from=ghcr.io/astral-sh/uv:0.13.0 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY scripts/shrink_models.py /tmp/
COPY artifacts/ease /tmp/artifacts/ease
COPY artifacts/item_item_full /tmp/artifacts/item_item_full
RUN .venv/bin/python /tmp/shrink_models.py /tmp/artifacts models
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

# 3. What runs in the server
FROM python:3.12-slim
RUN useradd --create-home app
WORKDIR /app
# From what changes least to what changes most: Docker reuses the first layers
COPY --from=python /app/models ./artifacts
COPY --from=python /app/.venv ./.venv
COPY artifacts/content_based ./artifacts/content_based
COPY artifacts/*.parquet ./artifacts/
COPY --from=web /web/dist ./web/dist
COPY api.py ./
USER app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
# Cloud Run chooses the port. No access log: Google already keeps its own
CMD ["sh", "-c", "exec uvicorn api:app --host 0.0.0.0 --port ${PORT:-8080} --no-access-log"]
