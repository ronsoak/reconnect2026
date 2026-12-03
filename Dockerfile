FROM caddy:2.10.2 AS caddy

FROM python:3.14.5-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    STATIC_ROOT=/app/staticfiles \
    MEDIA_ROOT=/data/media

WORKDIR /app

RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin reconnect
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --from=caddy /usr/bin/caddy /usr/local/bin/caddy
COPY manage.py ./
COPY reconnect/ reconnect/
COPY website/ website/
COPY static/ static/
COPY templates/ templates/
COPY migration/ migration/
COPY deploy/ deploy/
RUN mkdir -p /app/staticfiles && chown reconnect:reconnect /app/staticfiles

CMD ["/bin/sh", "/app/deploy/start-web.sh"]
