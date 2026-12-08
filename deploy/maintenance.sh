#!/bin/sh
set -eu
docker compose exec -T web python manage.py cleanup_imports
sh deploy/backup.sh
