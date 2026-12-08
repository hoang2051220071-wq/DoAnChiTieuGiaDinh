#!/bin/sh
set -eu
python manage.py migrate --noinput
python manage.py collectstatic --noinput
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --workers 1 --threads 1 --timeout 120 --access-logfile - --access-logformat '%(h)s %(m)s %(U)s %(s)s %(L)s'
