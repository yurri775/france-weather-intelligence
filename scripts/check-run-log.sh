#!/usr/bin/env bash
# Copy schema only into a new test DB, then apply migration 007 and run fixtures.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
database="weather_test_runs_$(date +%s)_$$"
docker compose exec -T postgres createdb -U weather_admin "$database"
trap 'docker compose exec -T postgres dropdb -U weather_admin "$database"' EXIT
docker compose exec -T postgres pg_dump -U weather_admin --schema-only --schema=raw \
    --exclude-table=raw.ingestion_runs weather |
    docker compose exec -T postgres psql -X -q -v ON_ERROR_STOP=1 -U weather_admin -d "$database"
docker compose exec -T postgres psql -X -q -U weather_admin -d "$database" < migrations/007_ingestion_runs.sql
docker compose exec -T postgres psql -X -q -U weather_admin -d "$database" < migrations/010_current_revisions.sql
docker compose run -T --rm --no-deps --build -e PGDATABASE="$database" -e PYTHONPATH=/app \
    -v "$PWD/ingestion/tests/check_run_log.py:/tmp/check_run_log.py:ro" \
    --entrypoint python collector /tmp/check_run_log.py

if [[ ${1:-} == --lifecycle ]]; then
    # Fresh fixture state for the concurrency and abrupt interruption checks.
    fixture_db="weather_test_runs_lifecycle_$(date +%s)_$$"
    docker compose exec -T postgres createdb -U weather_admin -T "$database" "$fixture_db"
    trap 'docker compose exec -T postgres dropdb -U weather_admin "$fixture_db"; docker compose exec -T postgres dropdb -U weather_admin "$database"' EXIT
    psql_fixture() {
        docker compose exec -T postgres psql -X -Atq -v ON_ERROR_STOP=1 -U weather_admin -d "$fixture_db" "$@"
    }
    run_lifecycle() {
        docker compose run -T --rm --no-deps -e PGDATABASE="$fixture_db" -e PYTHONPATH=/app \
            -v "$PWD/ingestion/tests/check_s14.py:/tmp/check_s14.py:ro" \
            --entrypoint python collector /tmp/check_s14.py "$@"
    }

    psql_fixture -c 'TRUNCATE raw.open_meteo_usage, raw.ingestion_runs, raw.weather_history'
    run_lifecycle
    psql_fixture -c "UPDATE raw.open_meteo_usage SET minute = date_trunc('minute', clock_timestamp()) - interval '2 minutes'"
    run_lifecycle quota-resume
    [[ $(psql_fixture -v days=1 -v apply=false < scripts/history-retention.sql) == 384 ]]
    [[ $(psql_fixture -c 'SELECT count(*) FROM raw.weather_history') == 385 ]]
    [[ $(psql_fixture -v days=1 -v apply=true < scripts/history-retention.sql) == 384 ]]
    [[ $(psql_fixture -v days=1 -v apply=true < scripts/history-retention.sql) == 0 ]]
    [[ $(psql_fixture -c 'SELECT count(*) FROM raw.weather_history') == 1 ]]
    printf '%s\n' 'History retention: preview matched deletion, recent row preserved, repeat removed zero.'
fi
