# --------------------------------------------------------------------------
# Frontend image — static SPA served by nginx, which also reverse-proxies API
# calls to the backend so the browser talks to a single origin.
# --------------------------------------------------------------------------
FROM nginx:1.27-alpine

# Custom server config (static files + /api and /health proxy).
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf

# Static assets.
COPY frontend/ /usr/share/nginx/html/

EXPOSE 80
