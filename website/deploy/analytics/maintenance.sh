#!/usr/bin/env bash
set -euo pipefail
umask 077
cd /srv/apps/analytics
compose=(/usr/bin/docker compose --env-file shared/.env -f compose.yaml)
# Keep event details for 180 days. Session records are maintained by Umami.
"${compose[@]}" exec -T db psql -v ON_ERROR_STOP=1 -U umami -d umami <<'SQL'
BEGIN;
DELETE FROM event_data WHERE website_event_id IN (SELECT event_id FROM website_event WHERE created_at < CURRENT_TIMESTAMP - INTERVAL '180 days');
DELETE FROM website_event WHERE created_at < CURRENT_TIMESTAMP - INTERVAL '180 days';
COMMIT;
SQL
mkdir -p shared/backups
backup="shared/backups/umami-$(date -u +%Y%m%dT%H%M%SZ).sql.gz"
"${compose[@]}" exec -T db pg_dump -U umami umami | gzip > "$backup.tmp"
gzip -t "$backup.tmp"
mv "$backup.tmp" "$backup"
find shared/backups -name 'umami-*.sql.gz' -type f -mtime +13 -delete
printf 'Analytics backup and retention completed.\n'
