FROM node:22-bookworm-slim AS builder
WORKDIR /srv/frontend
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
COPY web /srv/web
RUN npm run build

FROM nginx:1.28-alpine
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /srv/frontend/dist /usr/share/nginx/html
EXPOSE 3000
