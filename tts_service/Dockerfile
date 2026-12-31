FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VOICES_DIR=/data/voices

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl libespeak-ng1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv/tts

COPY requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY app.py lexicon.py download_voices.py ./

RUN mkdir -p /data/voices \
    && useradd --create-home --shell /bin/bash piper \
    && chown -R piper:piper /srv/tts /data/voices

USER piper

EXPOSE 5000

HEALTHCHECK --interval=15s --timeout=5s --start-period=60s --retries=5 \
    CMD curl -fsS http://127.0.0.1:5000/health || exit 1

CMD ["sh", "-c", "python download_voices.py && exec uvicorn app:app --host 0.0.0.0 --port 5000"]
