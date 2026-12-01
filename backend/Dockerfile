FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt \
    && groupadd --system app \
    && useradd --system --gid app --home-dir /app --no-create-home app

COPY --chown=app:app app ./app
COPY --chown=app:app alembic.ini .
COPY --chown=app:app alembic ./alembic

USER app:app
EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && exec gunicorn app.main:app --workers \"${WEB_CONCURRENCY:-1}\" --worker-class uvicorn.workers.UvicornWorker --bind \"0.0.0.0:${PORT:-8000}\" --access-logfile - --error-logfile -"]
