#!/usr/bin/env bash
# Hand scheduled current-weather collection to the Airflow stack.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
bash scripts/init-env.sh
bash scripts/init-airflow-env.sh

airflow_compose=(
    docker compose --env-file .env --env-file .env.airflow
    -f airflow.compose.yml -f airflow.weather.compose.yml
)
"${airflow_compose[@]}" config --quiet
docker compose up -d --wait postgres
docker compose exec -T postgres psql -X -U weather_admin -d weather \
    -f /docker-entrypoint-initdb.d/006_dbt.sql \
    -f /docker-entrypoint-initdb.d/008_dbt_sources.sql \
    -f /docker-entrypoint-initdb.d/009_dbt_operations.sql \
    -f /docker-entrypoint-initdb.d/010_current_revisions.sql \
    -f /docker-entrypoint-initdb.d/011_ingestion_run_activity.sql
docker compose --profile legacy stop collector-live
"${airflow_compose[@]}" up -d --build --wait --wait-timeout 180

dag_pattern='^(weather_(current_ingestion|forecast_ingestion|history_backfill)|air_quality_ingestion|data_quality_monitoring|database_maintenance)$'
for attempt in {1..12}; do
    count=$("${airflow_compose[@]}" exec -T metadata psql -X -Atq -v ON_ERROR_STOP=1 \
        -U airflow -d airflow -v pattern="$dag_pattern" <<'SQL'
SELECT count(*) FROM dag WHERE dag_id ~ :'pattern' AND NOT is_stale;
SQL
    )
    if [[ "$count" == 6 ]]; then
        "${airflow_compose[@]}" exec -T airflow-scheduler airflow dags unpause \
            --yes --treat-dag-id-as-regex "$dag_pattern"
        exit 0
    fi
    sleep 5
done
printf '%s\n' 'Weather DAGs did not become available.' >&2
exit 1
