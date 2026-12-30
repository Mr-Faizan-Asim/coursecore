# syntax=docker/dockerfile:1.7
# ---------------------------------------------------------------------------------
# CourseCore frontend: React build served by an unprivileged nginx that also
# reverse-proxies /api, /admin and /static to the Django backend.
# ---------------------------------------------------------------------------------

FROM node:26-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
ARG VITE_SHOW_DEMO_ACCOUNTS=true
ENV VITE_SHOW_DEMO_ACCOUNTS=${VITE_SHOW_DEMO_ACCOUNTS}
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.27-alpine AS runtime
LABEL org.opencontainers.image.title="coursecore-frontend" \
      org.opencontainers.image.licenses="MIT"

# Upstream for the API proxy; override at runtime (e.g. "coursecore-backend:8000" in k8s).
ENV BACKEND_UPSTREAM=backend:8000

COPY nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY nginx/security-headers.conf nginx/spa-headers.conf /etc/nginx/snippets/
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD wget -qO- http://127.0.0.1:8080/healthz || exit 1
