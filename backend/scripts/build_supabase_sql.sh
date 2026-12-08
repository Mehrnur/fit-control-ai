#!/usr/bin/env bash
# Build one SQL file (schema + all data) from a local, fully imported database, for loading into Supabase:
#   scripts/build_supabase_sql.sh postgresql://fit:fit@localhost:5432/fitfood out.sql
#   psql "$SUPABASE_DATABASE_URL" -f out.sql
set -euo pipefail
SRC="$1"; OUT="$2"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"
EXPORT_DB="fitfood_export_$$"
ADMIN="${SRC%/*}/postgres"
psql -q "$ADMIN" -c "CREATE DATABASE $EXPORT_DB TEMPLATE ${SRC##*/}"
EXP="${SRC%/*}/$EXPORT_DB"
# self-references are restored afterwards; the rollback journal stays local
psql -q "$EXP" -c "UPDATE food_items SET duplicate_of_id=NULL WHERE duplicate_of_id IS NOT NULL; TRUNCATE food_import_changes;"
pg_dump --data-only --no-owner --no-privileges --exclude-table=schema_migrations "$EXP" > "$TMP/data.sql"
psql -Atq "$SRC" -c "SELECT format('UPDATE food_items SET duplicate_of_id=%L WHERE id=%L;', duplicate_of_id, id) FROM food_items WHERE duplicate_of_id IS NOT NULL" > "$TMP/dups.sql"
psql -q "$ADMIN" -c "DROP DATABASE $EXPORT_DB"
{
  echo "-- Fit Control AI food database for Supabase. Generated $(date +%F). Data: USDA FoodData Central (CC0)."
  echo '\set ON_ERROR_STOP on'
  for f in "$HERE"/db/migrations/0*.sql; do cat "$f"; done
  echo 'BEGIN;'
  cat "$TMP/data.sql"
  echo "SELECT pg_catalog.set_config('search_path', 'public', false);"
  cat "$TMP/dups.sql"
  echo 'COMMIT;'
  echo 'ANALYZE;'
} > "$OUT"
rm -rf "$TMP"
echo "wrote $OUT"
