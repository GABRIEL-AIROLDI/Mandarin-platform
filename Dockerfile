FROM node:22.16.0-bookworm-slim AS frontend
WORKDIR /src
COPY web/package*.json ./
RUN npm ci
COPY web/ ./
RUN npm run lint && npm run build

FROM python:3.12.11-slim-bookworm
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY api/ api/
COPY scripts/ scripts/
COPY data/ data/
COPY audio/ audio/
COPY alembic.ini ./
COPY --from=frontend /src/dist web/dist
RUN useradd --system --uid 10001 learner
USER learner
CMD ["uvicorn","api.main:app","--host","0.0.0.0","--port","8080","--no-proxy-headers","--no-access-log"]
