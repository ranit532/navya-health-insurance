# React app served by unprivileged nginx with security headers (local MOCK stand-in for CloudFront).
FROM node:26-alpine AS build
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts
COPY frontend/ ./
COPY docs/diagrams /docs/diagrams
ARG VITE_API_URL=http://localhost:8000
ENV VITE_API_URL=$VITE_API_URL
RUN node scripts/copy-assets.mjs && npx tsc -b && npx vite build

FROM nginxinc/nginx-unprivileged:1.29-alpine
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY frontend/security-headers.inc /etc/nginx/snippets/security-headers.inc
COPY --from=build /web/dist /usr/share/nginx/html
EXPOSE 8080
