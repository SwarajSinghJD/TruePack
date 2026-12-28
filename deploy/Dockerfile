FROM node:24-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm AS api
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DJANGO_SETTINGS_MODULE=config.settings.production
WORKDIR /app/backend
COPY backend/requirements.txt /tmp/deps/application.txt
COPY deploy/requirements.txt /tmp/deps/server.txt
RUN pip install --no-cache-dir -r /tmp/deps/application.txt -r /tmp/deps/server.txt \
    && groupadd --gid 10001 truepack \
    && useradd --uid 10001 --gid truepack --no-create-home truepack \
    && install -d -o truepack -g truepack -m 0750 /srv/truepack/static /srv/truepack/media \
    && install -d -o truepack -g truepack -m 0700 /srv/truepack/evidence
COPY backend/ /app/backend/
COPY --from=frontend /build/dist/ /app/frontend/dist/
USER truepack
EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "2", "--timeout", "45", "--graceful-timeout", "30", "--max-requests", "2000", "--max-requests-jitter", "200"]

FROM caddy:2.11.9-alpine AS edge
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=frontend /build/dist/ /srv/frontend/
