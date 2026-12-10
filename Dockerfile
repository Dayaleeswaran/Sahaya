FROM node:22-bookworm-slim AS frontend
WORKDIR /build

COPY sahaya-web/package.json sahaya-web/package-lock.json ./
RUN npm ci

COPY sahaya-web/index.html sahaya-web/vite.config.js ./
COPY sahaya-web/public/ ./public/
COPY sahaya-web/src/ ./src/
ARG VITE_WHATSAPP_URL=""
ARG VITE_INTRO_TIMEOUT_MS=8000
RUN npm run build

FROM python:3.11-slim-bookworm
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates libgomp1 libopus0 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 sahaya \
    && useradd --no-create-home --uid 10001 --gid 10001 sahaya

WORKDIR /srv/sahaya/sahaya-api
COPY sahaya-api/requirements.txt ./
RUN python -m pip install -r requirements.txt \
    && install -d -o sahaya -g sahaya data/kb data/vision logs

COPY --chown=sahaya:sahaya sahaya-api/app/ ./app/
COPY --chown=sahaya:sahaya sahaya-api/data/kb/records.json ./data/kb/records.json
COPY --from=frontend /build/dist/ /srv/sahaya/sahaya-web/dist/

USER sahaya
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7861"]
