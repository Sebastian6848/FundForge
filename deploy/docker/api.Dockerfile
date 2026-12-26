FROM node:22-slim AS web
WORKDIR /web
COPY apps/web/package*.json ./
RUN npm ci --no-audit
COPY apps/web/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src FUNDFORGE_HOME=/app FLASK_HOST=0.0.0.0
COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv==0.13.9 && uv export --frozen --no-dev --no-emit-project -o /tmp/requirements.txt >/dev/null && pip install --no-cache-dir -r /tmp/requirements.txt
COPY src/ /app/src/
COPY apps/api/ /app/apps/api/
COPY apps/worker/ /app/apps/worker/
COPY apps/__init__.py /app/apps/
COPY --from=web /web/dist/ /app/apps/web/dist/
RUN useradd --create-home --uid 5678 appuser && mkdir -p /app/storage && chown appuser /app/storage
USER appuser
EXPOSE 5000
CMD ["python", "-m", "apps.api.server"]
