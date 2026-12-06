#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
case ${1:-} in
    ""|--coverage) ;;
    *) printf '%s\n' 'Usage: check-quality.sh [--coverage]' >&2; exit 2 ;;
esac
docker run --rm --user 65532:65532 -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 \
    -e WEATHER_QUALITY_MODE="${1:-}" \
    -v "$PWD:/project:ro" -w /project python:3.13.18-slim-bookworm sh -ec '
        python -m venv /tmp/quality
        . /tmp/quality/bin/activate
        pip install --quiet --disable-pip-version-check -r requirements-dev.txt
        ruff check --no-cache .
        mypy --cache-dir=/tmp/mypy-cache
        if [ "$WEATHER_QUALITY_MODE" = "--coverage" ]; then
            export COVERAGE_FILE=/tmp/ingestion.coverage
            coverage run --branch --source=ingestion/weather -m pytest -q -p no:cacheprovider
            coverage report -m
        else
            pytest -q -p no:cacheprovider
        fi
    '
