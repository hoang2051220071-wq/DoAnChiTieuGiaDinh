#!/bin/sh
set -eu
# Run from the compose project directory. Keep seven daily backups.
umask 077
mkdir -p backups
out="backups/sonha-$(date -u +%Y-%m-%d).dump"
tmp="$out.tmp"
trap 'rm -f "$tmp"' EXIT HUP INT TERM
docker compose exec -T db pg_dump -U sonha -d sonha -Fc > "$tmp"
test -s "$tmp"
mv "$tmp" "$out"
find backups -maxdepth 1 -name 'sonha-*.dump' -mtime +6 -type f -delete
