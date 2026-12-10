# Code Slop on Hugging Face Spaces (free, no card).
# Builds the latest code from GitHub: web app + API from one URL.

# 1. Get the source.
FROM alpine/git AS src
RUN git clone --depth 1 https://github.com/Dominati0/code-slop.git /repo

# 2. Build the web app.
FROM node:22-slim AS web
COPY --from=src /repo /repo
WORKDIR /repo/apps/web
RUN npm ci && npm run build

# 3. Install the API and the shared engine.
FROM python:3.12-slim AS api
RUN pip install --no-cache-dir "uv>=0.9,<1"
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY --from=src /repo /app
WORKDIR /app
RUN uv sync --locked --no-dev --package codeslop-api

# 4. Run it. AI and benchmarks are off; rate limiting stays on.
FROM python:3.12-slim
RUN useradd --create-home --uid 1000 user
COPY --from=api /app/.venv /app/.venv
COPY --from=api /app/packages /app/packages
COPY --from=api /app/services /app/services
COPY --from=api /app/apps/cli /app/apps/cli
COPY --from=web /repo/apps/web/dist /app/web
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    CODESLOP_ENV=production \
    CODESLOP_WEB_DIST=/app/web \
    CODESLOP_AI_PROVIDER=none \
    CODESLOP_BENCHMARKS_ENABLED=false \
    CODESLOP_RATE_LIMIT_PER_MINUTE=120
USER user
EXPOSE 7860
CMD ["sh", "-c", "exec uvicorn codeslop_api.main:app --host 0.0.0.0 --port ${PORT}"]
