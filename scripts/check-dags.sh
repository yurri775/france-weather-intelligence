#!/usr/bin/env bash
# Import the Airflow DAGs in the pinned image and verify the expected DAG set.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
version=${1:-${GITHUB_SHA:-local}}
image="france-weather-dag-check:${version:0:12}"
docker build --quiet --build-arg "WEATHER_VERSION=$version" -t "$image" airflow >/dev/null
fernet_key=$(python3 -c 'import base64, secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())')
docker run --rm --user 50000:0 \
    -e AIRFLOW_HOME=/tmp/airflow \
    -e AIRFLOW__CORE__DAGS_FOLDER=/opt/airflow/dags \
    -e AIRFLOW__CORE__LOAD_EXAMPLES=false \
    -e AIRFLOW__CORE__FERNET_KEY="$fernet_key" \
    -e PYTHONPATH=/opt/airflow/dags:/opt/weather \
    -v "$PWD/airflow/dags:/opt/airflow/dags:ro" \
    -v "$PWD/ingestion:/opt/weather/ingestion:ro" \
    -v "$PWD/dbt:/opt/weather/dbt:ro" \
    --entrypoint python "$image" -c '
from airflow.models import DagBag

bag = DagBag(dag_folder="/opt/airflow/dags")
assert not bag.import_errors, bag.import_errors
expected = {
    "weather_current_ingestion",
    "weather_forecast_ingestion",
    "air_quality_ingestion",
    "weather_history_backfill",
    "data_quality_monitoring",
    "database_maintenance",
}
assert set(bag.dags) == expected, sorted(bag.dags)
print(f"Airflow DAGs importés sans erreur : {len(bag.dags)} DAGs ({", ".join(sorted(bag.dags))}).")
'
docker image rm "$image" >/dev/null 2>&1 || true
