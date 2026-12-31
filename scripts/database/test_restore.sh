#!/usr/bin/env bash
# Restores the newest backup into a second database, compares it, and removes it again.
# Run on the server, from the project folder: scripts/database/test_restore.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
in_backup() { docker compose -f compose.production.yaml exec -T backup bash -c "$1"; }

in_backup '
  set -euo pipefail
  newest=$(ls /backups/resolvr-*.dump | tail -1)
  trap "dropdb --if-exists --force resolvr_restore_test" EXIT
  dropdb --if-exists --force resolvr_restore_test
  createdb resolvr_restore_test
  pg_restore --exit-on-error --dbname=resolvr_restore_test "$newest"
  facts="SELECT (SELECT version_num FROM alembic_version),
                (SELECT count(*) FROM policy_passages),
                (SELECT count(*) FROM pg_policies)"
  live=$(psql -At -d resolvr -c "$facts")
  restored=$(psql -At -d resolvr_restore_test -c "$facts")
  echo "live: $live, restored from $(basename "$newest"): $restored"
  [[ "$live" == "$restored" ]]
'
echo "✓ the backup can be restored"
