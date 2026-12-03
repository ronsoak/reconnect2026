#!/bin/sh
set -eu

if [ "$STATIC_ROOT" != /app/staticfiles ] || [ "$MEDIA_ROOT" != /data/media ]; then
    echo "STATIC_ROOT must be /app/staticfiles and MEDIA_ROOT must be /data/media." >&2
    exit 1
fi

mkdir -p "$MEDIA_ROOT"
chown reconnect:reconnect /data "$MEDIA_ROOT"
if ! su -s /bin/sh reconnect -c 'test -w "$MEDIA_ROOT" && test -x "$MEDIA_ROOT"'; then
    echo "The application user cannot write to or access $MEDIA_ROOT." >&2
    exit 1
fi
su -s /bin/sh reconnect -c 'python manage.py collectstatic --noinput'
exec supervisord -c /app/deploy/supervisord.conf
