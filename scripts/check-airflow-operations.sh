#!/usr/bin/env bash
# Verify S2.4 with an isolated Airflow project and a disposable weather database.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
suffix="$(date +%s)-$$"
project="weather-airflow-ops-test-$suffix"
database="weather_ops_test_${suffix//-/_}"
temp_dir=$(mktemp -d)
env_file="$temp_dir/.env.airflow"
db_created=0
unset AIRFLOW_DB_PASSWORD AIRFLOW_JWT_SECRET AIRFLOW_API_SECRET AIRFLOW_FERNET_KEY
export AIRFLOW_UI_PORT=0 AIRFLOW_WEATHER_DB="$database"
export WEATHER_QUALITY_SCHEDULE=manual WEATHER_MAINTENANCE_SCHEDULE=manual
export WEATHER_CURRENT_MAX_AGE_MINUTES=45 WEATHER_HISTORY_RETENTION_DAYS=90
compose() {
    docker compose --env-file .env --env-file "$env_file" \
        -f airflow.compose.yml -f airflow.weather.compose.yml -p "$project" "$@"
}
cleanup() {
    if [[ -f "$env_file" ]]; then
        compose down --volumes
    fi
    if [[ "$db_created" == 1 ]]; then
        docker compose exec -T postgres dropdb -U weather_admin "$database"
    fi
    rm -f -- "$env_file"
    rmdir -- "$temp_dir"
}
trap cleanup EXIT
trap 'printf "Airflow operations check failed at line %s\n" "$LINENO" >&2' ERR
warehouse_sql() {
    docker compose exec -T postgres psql -X -Atq -v ON_ERROR_STOP=1 -U weather_admin -d "$database" "$@"
}
airflow_sql() {
    compose exec -T metadata psql -X -Atq -v ON_ERROR_STOP=1 -U airflow -d airflow "$@"
}
airflow_cli() {
    compose exec -T airflow-scheduler airflow dags "$@"
}
wait_for_state() {
    local state
    for attempt in {1..60}; do
        state=$(airflow_sql -v id="$1" <<'SQL'
SELECT state FROM dag_run WHERE run_id = :'id';
SQL
        )
        case "$state" in
            "$2") return 0 ;;
            success|failed) printf '%s reached %s instead of %s\n' "$1" "$state" "$2" >&2; return 1 ;;
        esac
        sleep 3
    done
    printf '%s did not reach %s in time\n' "$1" "$2" >&2
    return 1
}

bash scripts/init-airflow-env.sh "$env_file"
docker compose exec -T postgres createdb -U weather_admin "$database"
db_created=1
docker compose exec -T postgres pg_dump -U weather_admin --schema-only --schema=raw weather |
    warehouse_sql > /dev/null
warehouse_sql <<'SQL'
INSERT INTO raw.dim_location (location_id, city, region, latitude, longitude, timezone)
VALUES ('test-fresh', 'Fresh fixture', 'Test', 48, 2, 'Europe/Paris'),
       ('test-stale', 'Stale fixture', 'Test', 49, 2, 'Europe/Paris');
INSERT INTO raw.weather_current (location_id, valid_at, retrieved_at, source, interval_seconds, readings)
VALUES ('test-fresh', now() - interval '5 minutes', now(), 'fixture', 900, '{}'),
       ('test-stale', now() - interval '2 hours', now(), 'fixture', 900, '{}');
INSERT INTO raw.weather_history
    (location_id, valid_at, retrieved_at, source, model, interval_seconds, readings)
VALUES ('test-fresh', now() - interval '100 days', now(), 'fixture', 'era5', 3600, '{}'),
       ('test-fresh', now() - interval '8 days', now(), 'fixture', 'era5', 3600, '{}');
SQL

compose up -d --wait --wait-timeout 240
for attempt in {1..20}; do
    count=$(airflow_sql -c 'SELECT count(*) FROM dag WHERE NOT is_stale')
    if [[ "$count" == 6 ]]; then break; fi
    sleep 3
done
[[ "$count" == 6 && $(airflow_sql -c 'SELECT count(*) FROM import_error') == 0 ]]
airflow_cli unpause --yes --treat-dag-id-as-regex '^(data_quality_monitoring|database_maintenance)$'
[[ $(airflow_sql -c 'SELECT count(*) FROM dag WHERE NOT is_paused') == 2 ]]
printf '%s\n' 'Six DAGs imported without errors. Starting the stale-data test.'

airflow_cli trigger data_quality_monitoring --run-id s24-stale
wait_for_state s24-stale failed
[[ $(airflow_sql -c "SELECT count(*) || ':' || max(try_number) FROM task_instance WHERE run_id = 's24-stale' AND task_id = 'check_current_quality' AND state = 'failed'") == 2:2 ]]
[[ $(airflow_sql -c "SELECT state FROM task_instance WHERE run_id = 's24-stale' AND task_id = 'alert_quality_failure'") == failed ]]
compose exec -T airflow-scheduler grep -R -q -F 'WEATHER_QUALITY_ALERT run_id=s24-stale' /opt/airflow/logs
compose exec -T airflow-scheduler grep -R -q -E 'Weather quality check failed:.*test-stale' /opt/airflow/logs
printf '%s\n' 'Quality failed after two attempts. The stale-city diagnosis and local alert are in the task logs.'

warehouse_sql <<'SQL'
INSERT INTO raw.weather_current (location_id, valid_at, retrieved_at, source, interval_seconds, readings)
VALUES ('test-stale', now() - interval '5 minutes', now(), 'fixture', 900, '{}');
SQL
airflow_cli trigger data_quality_monitoring --run-id s24-recovered
wait_for_state s24-recovered success
[[ $(airflow_sql -c "SELECT state FROM task_instance WHERE run_id = 's24-recovered' AND task_id = 'alert_quality_failure'") == skipped ]]

airflow_cli trigger database_maintenance --run-id s24-preview
wait_for_state s24-preview success
[[ $(airflow_sql -c "SELECT x.value ->> 'eligible_rows' FROM xcom_v2 x JOIN task_instance ti ON x.task_instance_id = ti.id WHERE ti.run_id = 's24-preview' AND x.key = 'return_value'") == 1 ]]
[[ $(warehouse_sql -c 'SELECT count(*) FROM raw.weather_history') == 2 ]]
printf '%s\n' 'Quality recovered and the alert was skipped. Retention reported one eligible row and preserved both fixtures.'
