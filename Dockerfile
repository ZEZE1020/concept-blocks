FROM node:22.23.4-bookworm-slim AS frontend-build

WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS application

COPY --from=ghcr.io/astral-sh/uv:0.9.21 /uv /uvx /bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:${PATH}" \
    APP_ENV=development \
    DATABASE_URL=sqlite:////app/data/accounts.sqlite3 \
    PUBLIC_BASE_URL=http://127.0.0.1:8000 \
    ALLOWED_HOSTS=localhost,127.0.0.1

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --compile-bytecode

COPY . ./
COPY --from=frontend-build /build/frontend/dist ./frontend/dist

RUN useradd --system --uid 10001 --create-home conceptblocks \
    && mkdir -p /app/data \
    && chown -R conceptblocks:conceptblocks /app/data

USER conceptblocks

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)"]

CMD ["sh", "-c", "alembic upgrade head && if [ ! -f data/conceptblocks.rl ]; then python seed.py; fi && exec python app.py --host 0.0.0.0 --port 8000"]
