# syntax=docker/dockerfile:1.7
# ---------------------------------------------------------------------------------
# CourseCore backend image (Django API, Celery worker and Celery beat share it).
#   docker build -t coursecore-backend .            # production image
#   docker build --target dev -t coursecore-dev .   # adds test/lint tooling
# ---------------------------------------------------------------------------------

ARG PYTHON_VERSION=3.12

# --- builder: resolve dependencies into an isolated virtualenv -------------------------
FROM python:${PYTHON_VERSION}-slim AS builder
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
COPY requirements/ requirements/
RUN python -m venv /opt/venv \
 && /opt/venv/bin/pip install --upgrade pip \
 && /opt/venv/bin/pip install -r requirements/base.txt

# --- runtime: slim, non-root ------------------------------------------------------
FROM python:${PYTHON_VERSION}-slim AS runtime
LABEL org.opencontainers.image.title="coursecore-backend" \
      org.opencontainers.image.description="CourseCore Django API + LangGraph agents" \
      org.opencontainers.image.licenses="MIT"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    DJANGO_SETTINGS_MODULE=config.settings.production

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/* \
 && groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --home-dir /app --shell /usr/sbin/nologin app

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY --chown=app:app . .

# Static files are collected at build time and served by WhiteNoise.
RUN DJANGO_SECRET_KEY=build-only-not-a-real-secret-0000000000000000000000000000 \
    python manage.py collectstatic --noinput \
 && chmod +x scripts/entrypoint.sh \
 && chown -R app:app /app/staticfiles

USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8000/api/health/live/ || exit 1

ENTRYPOINT ["/app/scripts/entrypoint.sh"]
CMD ["web"]

# --- dev: runtime + test/lint tooling (used by docker-compose.dev.yml) ---------------
FROM runtime AS dev
USER root
RUN pip install --no-cache-dir -r requirements/dev.txt
USER app
ENV DJANGO_SETTINGS_MODULE=config.settings.local
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
