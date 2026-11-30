FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1 AS runtime
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-fra tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.runtime.txt /tmp/requirements.txt
COPY requirements.lock.txt /tmp/constraints.txt
RUN --mount=type=cache,target=/root/.cache/pip pip install --disable-pip-version-check --timeout 60 -c /tmp/constraints.txt -r /tmp/requirements.txt
COPY --chown=10001:10001 alembic.ini /app/alembic.ini
COPY --chown=10001:10001 core /app/core
COPY --chown=10001:10001 services /app/services
COPY --chown=10001:10001 schemas /app/schemas
COPY --chown=10001:10001 prompts /app/prompts
COPY --chown=10001:10001 scripts /app/scripts
COPY --chown=10001:10001 deployment/migrations /app/deployment/migrations
COPY --chown=10001:10001 data/seed /app/data/seed
USER 10001:10001

FROM runtime AS ui
USER root
RUN --mount=type=cache,target=/root/.cache/pip pip install --disable-pip-version-check --timeout 60 -c /tmp/constraints.txt "streamlit==1.67.0"
COPY --chown=10001:10001 apps/ui /app/apps/ui
USER 10001:10001

FROM runtime AS gpu
USER root
COPY requirements.inference.txt /tmp/inference.txt
RUN pip install --disable-pip-version-check --no-cache-dir -r /tmp/inference.txt
USER 10001:10001
