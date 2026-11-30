FROM node:22-bookworm-slim AS frontend
WORKDIR /srv/frontend
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
COPY web /srv/web
RUN npm run build

FROM python:3.13-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates espeak-ng ffmpeg libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --create-home --uid 10001 farmer && install -d -o farmer /data
ENV HOME=/home/farmer FARM_DATA=/data PYTHONUNBUFFERED=1 PORT=10000
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY knowledge knowledge
COPY --from=frontend /srv/frontend/dist web
COPY web/languages.json web/languages.json
USER farmer
EXPOSE 10000
CMD ["python", "-m", "app.server"]
