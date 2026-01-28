FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# System deps for OpenCV/MediaPipe wheels in slim images
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-proctoring.txt ./
RUN pip install -r requirements.txt && pip install -r requirements-proctoring.txt

COPY . .

# Persisted data location (mounted in docker-compose)
ENV PROCTOR_DB_PATH=/data/proctoring.sqlite3 \
    PROCTOR_KEY_ID=docker-local

RUN chmod +x /app/docker/entrypoint.sh

EXPOSE 8501
ENTRYPOINT ["/app/docker/entrypoint.sh"]

