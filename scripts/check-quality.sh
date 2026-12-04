#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
docker run --rm --user 65532:65532 -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 \
    -v "$PWD:/project:ro" -w /project python:3.13.18-slim-bookworm sh -ec '
        python -m venv /tmp/quality
        . /tmp/quality/bin/activate
        pip install --quiet --disable-pip-version-check -r requirements-dev.txt
        ruff check --no-cache .
        mypy --cache-dir=/tmp/mypy-cache
        pytest -q -p no:cacheprovider
    '
