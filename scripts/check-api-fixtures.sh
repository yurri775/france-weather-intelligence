#!/usr/bin/env bash
# Verify missing data and unavailable PostgreSQL using an isolated API instance.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
database="weather_api_test_$(date +%s)_$$"
container="weather-api-test-$(date +%s)-$$"
docker compose exec -T postgres createdb -U weather_admin "$database"
cleanup() {
    docker rm -f "$container" >/dev/null 2>&1 || true
    docker compose exec -T postgres dropdb --if-exists -U weather_admin "$database"
}
trap cleanup EXIT
sql() {
    docker compose exec -T postgres psql -X -v ON_ERROR_STOP=1 -U weather_admin -d "$database" "$@"
}
docker compose exec -T postgres pg_dump -U weather_admin --schema-only --schema=raw weather |
    sql > /dev/null
sql <<'SQL'
INSERT INTO raw.dim_location (location_id, city, region, latitude, longitude, timezone, active)
VALUES ('test-city', 'Fixture', 'Test', 48, 2, 'Europe/Paris', true),
       ('inactive-city', 'Inactive fixture', 'Test', 48, 3, 'Europe/Paris', false);
SQL

docker compose --profile live run -d --no-deps --name "$container" \
    -e PGDATABASE="$database" -p 127.0.0.1::8000 api >/dev/null
address=$(docker port "$container" 8000/tcp)
for attempt in {1..30}; do
    if curl --fail --silent "http://$address/health" >/dev/null; then break; fi
    sleep 1
done
python3 scripts/check-api-v1.py --url "http://$address" --scenario empty

docker compose exec -T postgres pg_dump -U weather_admin --schema-only \
    --schema=staging --schema=intermediate --schema=analytics weather | sql > /dev/null
sql <<'SQL'
INSERT INTO raw.dim_location (location_id, city, region, latitude, longitude, timezone)
VALUES ('stale-city', 'Stale', 'Test', 48, 4, 'Europe/Paris'),
       ('fresh-city', 'Fresh', 'Test', 48, 5, 'Europe/Paris'),
       ('future-city', 'Future', 'Test', 48, 6, 'Europe/Paris');

INSERT INTO raw.weather_current (location_id, valid_at, retrieved_at, source, interval_seconds, readings)
VALUES ('stale-city', now() - interval '3 hours', now(), 'fixture', 900, '{"temperature_2m": 8}'),
       ('fresh-city', now() - interval '5 minutes', now(), 'fixture', 900, '{"temperature_2m": 8}'),
       ('future-city', now() + interval '3 hours', now(), 'fixture', 900, '{"temperature_2m": 8}');

INSERT INTO raw.weather_history
    (location_id, valid_at, retrieved_at, model, source, interval_seconds, readings)
SELECT l.location_id, t.hour, now(), 'era5', 'https://archive-api.open-meteo.com/v1/archive',
       3600, '{"temperature_2m": 8}'
FROM raw.dim_location l
CROSS JOIN generate_series('2026-11-24 23:00+00'::timestamptz,
                           '2026-11-25 22:00+00'::timestamptz, interval '1 hour') AS t(hour)
WHERE l.location_id IN ('test-city', 'stale-city');

INSERT INTO raw.ingestion_runs
    (run_id, pipeline_name, started_at, finished_at, status, cities_requested, cities_succeeded, error_count, owner_start)
VALUES (gen_random_uuid(), 'weather_current_ingestion', now() - interval '2 hours',
        now() - interval '1 hour', 'success', 4, 4, 0, now()),
       (gen_random_uuid(), 'weather_current_ingestion', now() - interval '30 minutes',
        now() - interval '20 minutes', 'partial', 4, 3, 1, now());
SQL
python3 scripts/check-api-v1.py --url "http://$address" --scenario degraded

docker compose exec -T postgres dropdb -U weather_admin "$database"
python3 scripts/check-api-v1.py --url "http://$address" --scenario offline
