# One container that serves the web app and the API from the same origin.
# Used by render.yaml; works on any host that runs Docker images.

# 1. Build the web app.
FROM node:22-slim AS web
WORKDIR /repo/apps/web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci
COPY apps/web/ ./
# The landing page and analyzer embed the sample files from examples/.
COPY examples/ /repo/examples/
RUN npm run build

# 2. Install the API and the shared engine.
FROM python:3.12-slim AS api
RUN pip install --no-cache-dir "uv>=0.9,<1"
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY packages/ packages/
COPY services/ services/
COPY apps/cli/ apps/cli/
RUN uv sync --locked --no-dev --package codeslop-api

# 3. Runtime image.
FROM python:3.12-slim
RUN useradd --create-home --uid 10001 codeslop
WORKDIR /app
COPY --from=api /app /app
COPY --from=web /repo/apps/web/dist /app/web
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    CODESLOP_ENV=production \
    CODESLOP_WEB_DIST=/app/web \
    CODESLOP_AI_PROVIDER=none \
    CODESLOP_BENCHMARKS_ENABLED=false
USER codeslop
EXPOSE 8000
# Hosts such as Render pass the port in $PORT.
CMD ["sh", "-c", "exec uvicorn codeslop_api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
