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

docker compose exec -T postgres dropdb -U weather_admin "$database"
python3 scripts/check-api-v1.py --url "http://$address" --scenario offline
