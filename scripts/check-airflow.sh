#!/usr/bin/env bash
# Verify S2.1 using an empty, isolated set of services and volumes.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
project="weather-airflow-test-$(date +%s)-$$"
temp_dir=$(mktemp -d)
env_file="$temp_dir/.env.airflow"
unset AIRFLOW_DB_PASSWORD AIRFLOW_JWT_SECRET AIRFLOW_API_SECRET AIRFLOW_FERNET_KEY
export AIRFLOW_UI_PORT=0 WEATHER_AIRFLOW_IMAGE="$project-airflow" WEATHER_VERSION=airflow-check
compose() {
    docker compose --env-file "$env_file" -f airflow.compose.yml -p "$project" "$@"
}
cleanup() {
    compose down --volumes
    rm -f -- "$env_file"
    rmdir -- "$temp_dir"
}
bash scripts/init-airflow-env.sh "$env_file"
trap cleanup EXIT
compose up -d --build --wait --wait-timeout 240

admin_address=$(compose port airflow-api 8080)
[[ "$admin_address" == 127.0.0.1:* ]]
curl --fail --silent --show-error "http://$admin_address/api/v2/monitor/health" |
    python3 -c '
import json
import sys
health = json.load(sys.stdin)
for component in ("metadatabase", "scheduler", "dag_processor"):
    assert health[component]["status"] == "healthy", health
print("Airflow HTTP health: metadata, scheduler and DAG processor healthy.")
'
[[ $(curl -sS -o /dev/null -w '%{http_code}' "http://$admin_address/api/v2/dags") == 401 ]]
[[ -n $(compose exec -T metadata psql -X -At -U airflow -d airflow -c "SELECT version_num FROM alembic_version") ]]
[[ -z $(docker port "$(compose ps -q metadata)") ]]
[[ $(docker inspect --format '{{.HostConfig.RestartPolicy.Name}}' "$(compose ps -q metadata)") == unless-stopped ]]
[[ $(compose exec -T airflow-api airflow version | tail -1) == 3.4.0 ]]

for service in metadata airflow-api airflow-scheduler airflow-dag-processor; do
    container=$(compose ps -q "$service")
    [[ $(docker inspect --format '{{.HostConfig.Privileged}}' "$container") == false ]]
    mounts=$(docker inspect --format '{{range .Mounts}}{{println .Source .Destination}}{{end}}' "$container")
    [[ "$mounts" != *docker.sock* ]]
    compose exec -T "$service" sh -ec '
        [ "$(id -u)" -ne 0 ]
        awk '"'"'
            /^Uid:/ { if ($2 == 0) exit 1 }
            /^CapEff:/ { if ($2 !~ /^0+$/) exit 1 }
            /^NoNewPrivs:/ { if ($2 != 1) exit 1 }
        '"'"' /proc/1/status
        [ ! -S /var/run/docker.sock ]
    '
done
printf '%s\n' 'Fresh Airflow 3.4.0 instance verified: migrated metadata, loopback and authenticated API, non-root processes without capabilities or Docker socket.'
