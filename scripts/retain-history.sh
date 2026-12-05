#!/usr/bin/env bash
# Preview (default) or apply the retention policy to the local warehouse.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ $# -lt 1 || $# -gt 2 || ! $1 =~ ^[1-9][0-9]*$ || ${2:---preview} != --preview && ${2:-} != --apply ]]; then
    printf 'Usage: %s DAYS [--preview|--apply]\n' "$0" >&2
    exit 2
fi
apply=false
if [[ ${2:-} == --apply ]]; then
    apply=true
fi
docker compose exec -T postgres psql -X -Atq -U weather_admin -d weather \
    -v days="$1" -v apply="$apply" < scripts/history-retention.sql
