#!/usr/bin/env bash
# Generate local Airflow secrets without replacing an existing environment.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
target=${1:-.env.airflow}
if [[ -f "$target" ]]; then
    printf '%s\n' "Airflow credentials already initialized in $target."
    exit 0
fi
umask 077
db_password=$(openssl rand -hex 32)
jwt_secret=$(openssl rand -hex 32)
api_secret=$(openssl rand -hex 32)
fernet_key=$(openssl rand -base64 32 | tr -- '+/' '-_')
(
    set -o noclobber
    printf 'AIRFLOW_DB_PASSWORD=%s\nAIRFLOW_JWT_SECRET=%s\nAIRFLOW_API_SECRET=%s\nAIRFLOW_FERNET_KEY=%s\n' \
        "$db_password" "$jwt_secret" "$api_secret" "$fernet_key" > "$target"
)
printf '%s\n' "Airflow credentials initialized in $target."
