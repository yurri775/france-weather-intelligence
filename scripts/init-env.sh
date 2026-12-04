#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
umask 077
if [[ -L .env ]]; then exit 1; fi
if [[ -e .env ]]; then
    if ! grep -q "^WEATHER_DBT_PASSWORD=" .env; then
        dbt_password=$(openssl rand -hex 32)
        printf "\nWEATHER_DBT_PASSWORD=%s\n" "$dbt_password" >> .env
    fi
    printf '%s\n' 'Existing .env preserved.'
    exit 0
fi
admin=$(openssl rand -hex 32)
writer=$(openssl rand -hex 32)
reader=$(openssl rand -hex 32)
set -o noclobber
printf 'POSTGRES_PASSWORD=%s\nWEATHER_WRITER_PASSWORD=%s\nWEATHER_READER_PASSWORD=%s\n' \
    "$admin" "$writer" "$reader" > .env
dbt_password=$(openssl rand -hex 32)
printf "WEATHER_DBT_PASSWORD=%s\n" "$dbt_password" >> .env
