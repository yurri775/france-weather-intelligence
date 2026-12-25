"""Verify upstream timeouts, preserved PostgreSQL readings and the browser warning."""

import os
import secrets
import shutil
import socket
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ["docker", "compose"]
POSTGRES = [*COMPOSE, "exec", "-T", "postgres"]
API_PROGRAM = """
import signal

import uvicorn
from coverage import Coverage

# Uvicorn exits gracefully, then replays SIGTERM to the original handler.
signal.signal(signal.SIGTERM, lambda *_: None)
measurement = Coverage(branch=True, source=["app"], data_file="/tmp/weather-api.coverage")
with measurement.collect():
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000)
print("FastAPI coverage for the outage scenario", flush=True)
measurement.report(show_missing=True)
"""
SCHEMAS = """
CREATE SCHEMA staging AUTHORIZATION weather_dbt;
CREATE SCHEMA intermediate AUTHORIZATION weather_dbt;
CREATE SCHEMA analytics AUTHORIZATION weather_dbt;
GRANT USAGE ON SCHEMA analytics TO weather_reader;
ALTER DEFAULT PRIVILEGES FOR ROLE weather_dbt IN SCHEMA analytics GRANT SELECT ON TABLES TO weather_reader;
"""


def run(command, **kwargs):
    return subprocess.run(command, cwd=ROOT, check=True, **kwargs)


def output(command):
    return run(command, capture_output=True, text=True).stdout.strip()


def setup_database(name):
    schema = run([
        *POSTGRES, "pg_dump", "-U", "weather_admin", "--schema-only", "--schema=raw", "weather",
    ], capture_output=True).stdout
    sql = [*POSTGRES, "psql", "-Xq", "-v", "ON_ERROR_STOP=1", "-U", "weather_admin", "-d", name]
    run(sql, input=schema)
    run(sql, input=SCHEMAS.encode())
    run([*COMPOSE, "run", "-T", "--rm", "--no-deps", "-e", f"DBT_DBNAME={name}", "dbt", "run"])


def prepare_frontend(root):
    frontend = root / "frontend"
    shutil.copytree(
        ROOT / "frontend", frontend,
        ignore=shutil.ignore_patterns(
            ".env", ".env.*", "node_modules", ".next", "test-results", "playwright-report",
            "*.tsbuildinfo", "next-env.d.ts",
        ),
    )
    for args in (["ci", "--prefer-offline"], ["run", "build"]):
        run(["npm", "--prefix", str(frontend), *args])
    return frontend


def collector(database, phase):
    fixture = ROOT / "ingestion/tests/check_weather_outage.py"
    run([
        *COMPOSE, "run", "-T", "--rm", "--no-deps", "-e", f"PGDATABASE={database}", "-e", "PYTHONPATH=/app",
        "-v", f"{fixture}:/tmp/check_weather_outage.py:ro", "--entrypoint", "python", "collector",
        "/tmp/check_weather_outage.py", phase,
    ])


def check_browser(frontend, base, phase):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {**os.environ, "WEATHER_API_URL": base, "WEATHER_OUTAGE_PHASE": phase, "PORT": str(port)}
    env.pop("DASHBOARD_URL", None)
    run(["npm", "--prefix", str(frontend), "run", "test:dashboard"], env=env)


def start_api(database, container):
    package = next(
        line for line in (ROOT / "requirements-dev.txt").read_text().splitlines() if line.startswith("coverage==")
    )
    start = """
        python -m pip install --quiet --disable-pip-version-check --target /tmp/weather-coverage "$1"
        export PYTHONPATH=/tmp/weather-coverage
        exec python -c "$2"
    """
    run([
        *COMPOSE, "--profile", "live", "run", "-d", "--no-deps", "--name", container,
        "-e", f"PGDATABASE={database}", "-p", "127.0.0.1::8000", "--entrypoint", "sh", "api",
        "-ec", start, "fixture", package, API_PROGRAM,
    ])
    address = output(["docker", "port", container, "8000/tcp"])
    if not address.startswith("127.0.0.1:"):
        raise RuntimeError("The fixture API must listen on localhost")
    base = f"http://{address}"
    for _ in range(60):
        try:
            with urlopen(f"{base}/ready", timeout=3) as reply:
                if reply.status == 200:
                    return base
        except OSError:
            time.sleep(1)
    raise RuntimeError("The fixture API did not become ready")


def main():
    key = secrets.token_hex(5)
    database = f"weather_outage_test_{key}"
    container = f"weather-outage-api-{key}"
    with TemporaryDirectory(prefix="weather-outage-") as directory:
        frontend = prepare_frontend(Path(directory))
        run([*COMPOSE, "--profile", "live", "build", "api", "collector"])
        run([*POSTGRES, "createdb", "-U", "weather_admin", database])
        try:
            setup_database(database)
            base = start_api(database, container)
            print("Étape 1/3 · Open-Meteo répond : relevé initial à 7,8 °C.", flush=True)
            collector(database, "fresh")
            check_browser(frontend, base, "fresh")

            # Advance the age of the synthetic sample by one hour without waiting.
            run([
                *POSTGRES, "psql", "-Xq", "-v", "ON_ERROR_STOP=1", "-U", "weather_admin", "-d", database,
                "-c", """UPDATE raw.weather_current
                         SET valid_at = valid_at - interval '1 hour', retrieved_at = retrieved_at - interval '1 hour'
                         WHERE location_id = 'paris'""",
            ])
            print("Étape 2/3 · Open-Meteo indisponible : dernier relevé conservé et badge « Relevé ancien ».", flush=True)
            collector(database, "stale")
            check_browser(frontend, base, "stale")
            print("Étape 3/3 · Open-Meteo revient : nouveau relevé à 9,2 °C et badge « À jour ».", flush=True)
            collector(database, "recovered")
            rows = output([
                *POSTGRES, "psql", "-XAtq", "-v", "ON_ERROR_STOP=1", "-U", "weather_admin", "-d", database,
                "-c", """SELECT count(*) || '|' || max((readings->>'temperature_2m')::numeric)
                         FROM raw.weather_current WHERE location_id = 'paris'""",
            ])
            if rows != "2|9.2":
                raise RuntimeError(f"Unexpected Paris history after recovery: {rows!r}")
            check_browser(frontend, base, "recovered")
            print("Scénario de panne validé : disponible → périmé avec avertissement → reprise fraîche.", flush=True)
            run(["docker", "stop", container], stdout=subprocess.DEVNULL)
            logs = output(["docker", "logs", container])
            marker = "FastAPI coverage for the outage scenario"
            if marker not in logs or "TOTAL" not in logs:
                raise RuntimeError("Coverage report for the fixture API is missing")
            print(logs[logs.index(marker):], flush=True)
        finally:
            subprocess.run(["docker", "rm", "-f", container], cwd=ROOT, check=False, capture_output=True)
            run([*POSTGRES, "dropdb", "--if-exists", "-U", "weather_admin", database])


if __name__ == "__main__":
    main()
