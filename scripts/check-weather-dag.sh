#!/usr/bin/env bash
# Verify two consecutive completed scheduled runs on the pinned Airflow 3.4 schema.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
airflow_compose=(
    docker compose --env-file .env --env-file .env.airflow
    -f airflow.compose.yml -f airflow.weather.compose.yml
)
warehouse_sql() {
    docker compose exec -T postgres psql -X -Atq -v ON_ERROR_STOP=1 -U weather_admin -d weather "$@"
}
airflow_sql() {
    "${airflow_compose[@]}" exec -T metadata psql -X -Atq -v ON_ERROR_STOP=1 -U airflow -d airflow "$@"
}

legacy_running=$(docker compose --profile legacy ps --status running -q collector-live)
[[ -z "$legacy_running" ]]
records=$(airflow_sql -v until="${1:-infinity}" <<'SQL'
WITH recent AS (
    SELECT dag_id, run_id, run_after, state
    FROM dag_run
    WHERE dag_id = 'weather_current_ingestion'
      AND run_type = 'scheduled'
      AND state IN ('success', 'failed')
      AND run_after <= :'until'::timestamptz
    ORDER BY run_after DESC LIMIT 2
)
SELECT r.run_id, r.state, x.value #>> '{}'
FROM recent r
LEFT JOIN task_instance ti
    ON ti.dag_id = r.dag_id AND ti.run_id = r.run_id AND ti.task_id = 'collect_current'
LEFT JOIN xcom_v2 x ON x.task_instance_id = ti.id AND x.key = 'return_value'
ORDER BY r.run_after;
SQL
)
mapfile -t runs <<< "$records"
[[ ${#runs[@]} -eq 2 ]] || { printf '%s\n' 'Waiting for two completed scheduled runs.' >&2; exit 1; }
observed_unchanged=0
for record in "${runs[@]}"; do
    IFS='|' read -r airflow_id airflow_state warehouse_id <<< "$record"
    [[ "$airflow_state" == success && "$warehouse_id" =~ ^[0-9a-f-]{36}$ ]]
    summary=$(warehouse_sql -v id="$warehouse_id" <<'SQL'
SELECT status, cities_requested, cities_succeeded, records_received, records_inserted,
       records_updated, records_unchanged, error_count
FROM raw.ingestion_runs
WHERE run_id = :'id'::uuid AND pipeline_name = 'weather_current_ingestion';
SQL
)
    IFS='|' read -r status requested succeeded received inserted revised unchanged errors <<< "$summary"
    [[ "$status" == success && "$requested" -gt 0 && "$requested" -eq "$succeeded" ]]
    [[ "$received" -eq "$requested" && "$received" -eq $((inserted + revised + unchanged)) && "$errors" -eq 0 ]]
    if [[ ${EXPECT_DBT:-0} == 1 ]]; then
        verified=$(airflow_sql -v id="$airflow_id" -v warehouse_id="$warehouse_id" <<'SQL'
SELECT count(*)
FROM task_instance c
JOIN task_instance b ON b.dag_id = c.dag_id AND b.run_id = c.run_id
    AND b.task_id = 'build_weather_models' AND b.state = 'success'
JOIN task_instance v ON v.dag_id = c.dag_id AND v.run_id = c.run_id
    AND v.task_id = 'validate_weather_models' AND v.state = 'success'
JOIN xcom_v2 xb ON xb.task_instance_id = b.id AND xb.key = 'return_value'
JOIN xcom_v2 xv ON xv.task_instance_id = v.id AND xv.key = 'return_value'
WHERE c.dag_id = 'weather_current_ingestion' AND c.run_id = :'id'
    AND c.task_id = 'collect_current' AND c.state = 'success'
    AND c.end_date <= b.start_date AND b.end_date <= v.start_date
    AND xb.value #>> '{}' = :'warehouse_id' AND xv.value #>> '{}' = :'warehouse_id';
SQL
        )
        [[ "$verified" == 1 ]]
        printf '%s\n' 'Collect -> dbt run -> dbt validation succeeded with the same ingestion UUID.'
    fi
    observed_unchanged=$((observed_unchanged + unchanged))
    printf '%s -> %s : %s cities, %s inserted, %s revised, %s unchanged\n' \
        "$airflow_id" "$warehouse_id" "$succeeded" "$inserted" "$revised" "$unchanged"
done
if [[ ${EXPECT_UNCHANGED:-0} == 1 ]]; then
    [[ "$observed_unchanged" -gt 0 ]]
fi
[[ $(warehouse_sql -c 'SELECT count(*) - count(DISTINCT (location_id, valid_at, source)) FROM raw.weather_current') == 0 ]]
printf '%s\n' 'No duplicate current-weather rows. Legacy scheduler stopped.'
