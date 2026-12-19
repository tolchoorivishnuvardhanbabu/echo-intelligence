# Speech server: FastAPI + Faster-Whisper + NLLB-200 + MMS-TTS + FFmpeg.
# Build:  docker build -t speech-api backend
# Run:    docker run -p 8000:8000 speech-api
FROM python:3.13-slim

# CPU wheels by default. For an NVIDIA GPU host build with:
#   --build-arg TORCH_INDEX_URL=https://download.pytorch.org/whl/cu124
ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu
# Whisper size baked into the image. Fixed here (not "auto") because the build machine and the
# machine that runs the container usually differ. See docs/DEPLOYMENT.md for sizing.
ARG STT_MODEL=small
# "true" downloads the models into the image (~3.5 GB) so a restart never re-downloads them.
ARG PRELOAD_MODELS=true
ARG TTS_PRELOAD_LANGUAGES=en,hi,te,ta,kn,ml

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/app/models \
    HF_HUB_DISABLE_TELEMETRY=1 \
    STT_MODEL=${STT_MODEL} \
    DATABASE_PATH=/app/data/history.sqlite3 \
    TTS_OUTPUT_DIR=/app/data/tts_output \
    TEMP_DIR=/app/data/uploads \
    PORT=8000

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Hugging Face Spaces runs containers as user 1000; use the same user everywhere.
RUN useradd --create-home --uid 1000 app \
    && mkdir -p /app/models /app/data \
    && chown -R app:app /app
WORKDIR /app
USER app
ENV PATH=/home/app/.local/bin:$PATH

COPY --chown=app:app requirements.txt .
RUN pip install --user torch==2.16.0 --index-url ${TORCH_INDEX_URL} \
    && pip install --user -r requirements.txt

COPY --chown=app:app app ./app
COPY --chown=app:app scripts ./scripts

RUN if [ "$PRELOAD_MODELS" = "true" ]; then \
      TTS_PRELOAD_LANGUAGES="$TTS_PRELOAD_LANGUAGES" python scripts/download_models.py; \
    fi

EXPOSE 8000
# Generous start period: the first start may still download models when PRELOAD_MODELS=false.
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
    CMD python -c "import os,urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT','8000'), timeout=4).status == 200 else 1)"

# One worker: the models live in this process's memory, and the job queue and request limits
# count per process. --proxy-headers makes the request limit see the visitor's address behind
# a platform proxy (Hugging Face, Render, Railway, Caddy).
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --proxy-headers --forwarded-allow-ips='*' --timeout-keep-alive 75"]
