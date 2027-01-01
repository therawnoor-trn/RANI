FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml ./pyproject.toml
COPY app ./app
COPY migrations ./migrations
COPY alembic.ini ./alembic.ini
RUN pip install --no-cache-dir '.[postgres]' \
    && addgroup --system --gid 10001 rani \
    && adduser --system --uid 10001 --ingroup rani rani \
    && chown -R rani:rani /app
USER rani
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && unset MIGRATION_DATABASE_URL && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
