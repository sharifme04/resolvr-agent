#!/usr/bin/env bash
# Backs the database up when it starts and then once a day. Keeps seven days.
set -euo pipefail
while true; do
  file="/backups/resolvr-$(date -u +%Y%m%dT%H%M%SZ).dump"
  # Under another name first, so a broken backup never looks like a finished one.
  pg_dump --format=custom --file="$file.part" resolvr && mv "$file.part" "$file"
  echo "backup_written file=$(basename "$file") bytes=$(stat -c %s "$file")"
  find /backups -name 'resolvr-*' -mtime +7 -delete
  sleep 86400
done
