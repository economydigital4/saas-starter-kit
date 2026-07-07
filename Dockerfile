# --------------------------------------------------------------------------
# Backend image — FastAPI served by uvicorn.
# A slim, single-stage build: install dependencies first (cached layer), then
# copy the application. Runs as a non-root user.
# --------------------------------------------------------------------------
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Dependencies (leverage layer caching).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application code and seed script.
COPY app ./app
COPY scripts ./scripts

# Run as an unprivileged user. Create the data directory (used by the compose
# named volume for the SQLite file) and hand both it and the app to that user;
# an empty named volume inherits this mountpoint's ownership on first mount.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /app /data
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0) if urllib.request.urlopen('http://localhost:8000/health').status==200 else sys.exit(1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
