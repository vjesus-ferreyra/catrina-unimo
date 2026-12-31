# syntax=docker/dockerfile:1

FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv/app

COPY requirements.txt ./
RUN pip install --upgrade pip \
    && pip install -r requirements.txt

# --- Etapa de pruebas / calidad (pytest + ruff) ---
FROM base AS test

COPY requirements-dev.txt ./
RUN pip install -r requirements-dev.txt

COPY pyproject.toml alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY tts_service/lexicon.py ./tts_service/lexicon.py
COPY tests ./tests

CMD ["pytest", "-v"]

# --- Etapa de ejecución (producción y desarrollo) ---
FROM base AS runtime

COPY pyproject.toml alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY scripts/entrypoint.sh /usr/local/bin/entrypoint.sh

RUN chmod +x /usr/local/bin/entrypoint.sh \
    && mkdir -p /data/audios/wav /data/audios/mp3 \
    && useradd --create-home --shell /bin/bash catrina \
    && chown -R catrina:catrina /srv/app /data/audios

USER catrina

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
    CMD curl -fsS http://127.0.0.1:8000/health || exit 1

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
