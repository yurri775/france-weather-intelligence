#!/usr/bin/env bash
set -euo pipefail

psql_admin() {
    docker compose exec -T postgres psql -X -v ON_ERROR_STOP=1 -At -U weather_admin "$@"
}

psql_admin -d weather <<'SQL'
DO $$
BEGIN
    IF (SELECT count(*) FROM raw.dim_location) < 20 THEN
        RAISE EXCEPTION 'Expected at least 20 configured locations';
    END IF;
    IF (SELECT count(DISTINCT location_id) FROM raw.weather_current) < 20 THEN
        RAISE EXCEPTION 'Expected samples for at least 20 locations';
    END IF;
    IF NOT has_table_privilege('weather_reader', 'raw.weather_current', 'SELECT')
       OR has_table_privilege('weather_reader', 'raw.weather_current', 'INSERT,UPDATE,DELETE')
       OR has_any_column_privilege('weather_reader', 'raw.weather_current', 'UPDATE')
       OR has_table_privilege('weather_writer', 'raw.weather_current', 'UPDATE,DELETE')
       OR has_column_privilege('weather_writer', 'raw.weather_current', 'valid_at', 'UPDATE')
       OR NOT has_column_privilege('weather_writer', 'raw.weather_current', 'readings', 'UPDATE') THEN
        RAISE EXCEPTION 'Unexpected warehouse privileges';
    END IF;
END $$;
SQL

restore_db="weather_restore_$(date +%s)_$$"
docker compose exec -T postgres createdb -U weather_admin "$restore_db"
trap 'docker compose exec -T postgres dropdb -U weather_admin "$restore_db"' EXIT
docker compose exec -T postgres pg_dump -U weather_admin -Fc weather |
    docker compose exec -T postgres pg_restore -U weather_admin -d "$restore_db" \
        --single-transaction --exit-on-error
query='SELECT count(*) FROM raw.weather_current'
original=$(psql_admin -d weather -c "$query")
restored=$(psql_admin -d "$restore_db" -c "$query")
[[ "$original" == "$restored" ]]
[[ $(psql_admin -d "$restore_db" -c "SELECT has_table_privilege('weather_reader', 'raw.weather_current', 'SELECT')") == t ]]
printf 'Warehouse and restore verified: %s samples.\n' "$restored"
