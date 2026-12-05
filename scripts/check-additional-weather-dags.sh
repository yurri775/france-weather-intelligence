#!/usr/bin/env bash
# Verify recorded runs. With --trigger, collect real data including a missing archival day.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
prefix=${1:?Provide a run ID prefix}
city=${2:?Provide a city ID}
day=${3:?Provide a UTC date}
mode=${4:-}
[[ "$prefix" =~ ^[a-zA-Z0-9_-]+$ && "$city" =~ ^[a-z0-9-]+$ && "$day" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]
[[ -z "$mode" || "$mode" == --trigger ]]
compose=(
    docker compose --env-file .env --env-file .env.airflow
    -f airflow.compose.yml -f airflow.weather.compose.yml
)
airflow_sql() {
    "${compose[@]}" exec -T metadata psql -X -Atq -v ON_ERROR_STOP=1 -U airflow -d airflow "$@"
}
warehouse_sql() {
    docker compose exec -T postgres psql -X -Atq -v ON_ERROR_STOP=1 -U weather_admin -d weather "$@"
}
history_count() {
    warehouse_sql -v city="$city" -v day="$day" <<'SQL'
SELECT count(*) FROM raw.weather_history
WHERE location_id = :'city' AND model = 'era5'
  AND valid_at >= (:'day'::date::timestamp AT TIME ZONE 'UTC')
  AND valid_at < ((:'day'::date + 1)::timestamp AT TIME ZONE 'UTC');
SQL
}
trigger() {
    "${compose[@]}" exec -T airflow-scheduler airflow dags trigger "$1" --run-id "$2" "${@:3}"
}
wait_success() {
    local state
    for attempt in {1..60}; do
        state=$(airflow_sql -v dag_id="$1" -v run_id="$2" <<'SQL'
SELECT state FROM dag_run WHERE dag_id = :'dag_id' AND run_id = :'run_id';
SQL
        )
        case "$state" in
            success) return 0 ;;
            failed) printf '%s failed\n' "$2" >&2; return 1 ;;
        esac
        sleep 5
    done
    printf '%s did not finish in time\n' "$2" >&2
    return 1
}
check_run() {
    local dag_id=$1 run_id=$2 expected_received=$3
    local uuid summary status requested succeeded received inserted errors
    uuid=$(airflow_sql -v dag_id="$dag_id" -v run_id="$run_id" <<'SQL'
SELECT x.value #>> '{}'
FROM dag_run r
JOIN task_instance ti ON ti.dag_id = r.dag_id AND ti.run_id = r.run_id
JOIN xcom_v2 x ON x.task_instance_id = ti.id AND x.key = 'return_value'
WHERE r.dag_id = :'dag_id' AND r.run_id = :'run_id'
  AND r.run_type = 'manual' AND r.state = 'success';
SQL
    )
    [[ "$uuid" =~ ^[a-f0-9-]{36}$ ]]
    summary=$(warehouse_sql -v uuid="$uuid" -v pipeline="$dag_id" <<'SQL'
SELECT status, cities_requested, cities_succeeded, records_received, records_inserted, error_count
FROM raw.ingestion_runs
WHERE run_id = :'uuid'::uuid AND pipeline_name = :'pipeline';
SQL
    )
    IFS='|' read -r status requested succeeded received inserted errors <<< "$summary"
    [[ "$status" == success && "$requested" -gt 0 && "$requested" -eq "$succeeded" ]]
    [[ "$received" -eq $((requested * expected_received)) && "$errors" -eq 0 ]]
    if [[ "$dag_id" == weather_history_backfill ]]; then
        [[ "$requested" -eq 1 && "$inserted" -eq "$expected_received" ]]
    fi
    printf '%s -> %s : %s cities, %s received, %s inserted, zero errors\n' \
        "$run_id" "$uuid" "$succeeded" "$received" "$inserted"
}

if [[ "$mode" == --trigger ]]; then
    [[ $(history_count) == 0 ]] || { printf '%s\n' 'Choose a missing city/day for the history test.' >&2; exit 1; }
    printf -v history_conf '{"city":"%s","start":"%s","end":"%s"}' "$city" "$day" "$day"
    trigger weather_forecast_ingestion "$prefix-forecast"
    trigger air_quality_ingestion "$prefix-air"
    trigger weather_history_backfill "$prefix-history" --conf "$history_conf"
    wait_success weather_history_backfill "$prefix-history"
    trigger weather_history_backfill "$prefix-resume" --conf "$history_conf"
    wait_success weather_forecast_ingestion "$prefix-forecast"
    wait_success air_quality_ingestion "$prefix-air"
    wait_success weather_history_backfill "$prefix-resume"
fi

check_run weather_forecast_ingestion "$prefix-forecast" 175
check_run air_quality_ingestion "$prefix-air" 72
check_run weather_history_backfill "$prefix-history" 24
check_run weather_history_backfill "$prefix-resume" 0
[[ $(history_count) == 24 ]]
