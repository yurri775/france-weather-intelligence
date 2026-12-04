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
docker compose run -T --rm --build -e PGDATABASE="$database" -e PYTHONPATH=/app \
    -v "$PWD/ingestion/tests/check_run_log.py:/tmp/check_run_log.py:ro" \
    --entrypoint python collector /tmp/check_run_log.py
