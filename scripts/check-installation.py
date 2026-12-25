"""Verify the documented installation and recovery on disposable Docker projects."""

import hashlib
import json
import os
import re
import secrets
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
TABLES = (
    "dim_location", "weather_current", "weather_history", "forecast_snapshot",
    "forecast_hourly", "forecast_daily", "air_quality", "ingestion_runs", "open_meteo_usage",
)
SOURCE_FOLDERS = ("airflow", "backend", "dbt", "frontend", "ingestion", "migrations", "scripts")
SOURCE_FILES = (
    ".dockerignore", ".env.example", "Makefile", "docker-compose.yml",
    "airflow.compose.yml", "airflow.weather.compose.yml",
)
IGNORE = shutil.ignore_patterns(
    ".env", ".env.*", "node_modules", ".next", "test-results", "playwright-report",
    "__pycache__", "*.tsbuildinfo", "next-env.d.ts",
)
ISOLATED_ENV = {
    key: value for key, value in os.environ.items()
    if not key.startswith(("COMPOSE_", "WEATHER_", "AIRFLOW_", "POSTGRES_", "OPEN_METEO_"))
}
ISOLATED_ENV["NEXT_TELEMETRY_DISABLED"] = "1"


def run(root, command, *, capture=False, **kwargs):
    return subprocess.run(command, cwd=root, env=ISOLATED_ENV, check=True, capture_output=capture, **kwargs)


def output(root, command):
    return run(root, command, capture=True, text=True).stdout.strip()


def append_settings(path, settings):
    with path.open("a", encoding="utf-8") as file:
        for key, value in settings.items():
            file.write(f"\n{key}={value}")
        file.write("\n")


def only_local_port(address):
    if re.fullmatch(r"127\.0\.0\.1:[1-9][0-9]*", address) is None:
        raise RuntimeError(f"Expected a dynamically allocated localhost port, got {address!r}")
    return f"http://{address}"


def request(base, path):
    with urlopen(base + path, timeout=7) as reply:
        return reply.read()


def wait_for(check, description, timeout=120):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if check():
                return
        except OSError:
            pass
        time.sleep(2)
    raise RuntimeError(f"Timed out waiting for {description}")


def postgres(root, compose, database, query):
    client = ["psql", "-XAtq", "-v", "ON_ERROR_STOP=1", "-U", "weather_admin", "-d", database, "-c", query]
    return output(root, [*compose, "exec", "-T", "postgres", *client])


def fingerprint(root, compose, database):
    queries = [
        f"SELECT '{table}', count(*), coalesce(md5(string_agg(to_jsonb(t)::text, ',' "
        f"ORDER BY to_jsonb(t)::text)), '-') FROM raw.{table} t"
        for table in TABLES
    ]
    return postgres(root, compose, database, " UNION ALL ".join(queries) + " ORDER BY 1")


def start_frontend(root, api_url):
    config = root / "frontend/.env.local"
    append_settings(config, {"WEATHER_API_URL": api_url})
    for args in (["ci"], ["run", "build"]):
        run(root, ["npm", "--prefix", "frontend", *args])

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with (root / "dashboard.log").open("w") as log:
        process = subprocess.Popen(
            ["npm", "--prefix", "frontend", "run", "start", "--", "--port", str(port)],
            cwd=root, env=ISOLATED_ENV, start_new_session=True,
            stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
        )
        try:
            base = f"http://127.0.0.1:{port}"
            wait_for(lambda: b"overview-temperature" in request(base, "/"), "Next.js dashboard")
            def operations_ready():
                operations = request(base, "/operations")
                return b"database_maintenance" in operations and b"/dags/weather_current_ingestion/runs/" in operations

            wait_for(operations_ready, "Airflow DAGs and the validation link in Operations", timeout=60)
            assert b"Ville favorite" in request(base, "/parametres")
            print("Dashboard overview, Operations and Settings returned HTTP 200.", flush=True)
        finally:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            process.wait(timeout=15)


def verify_airflow_cycle(root, airflow, weather, run_id):
    run(root, [*airflow, "exec", "-T", "airflow-scheduler", "airflow", "dags", "trigger",
               "--run-id", run_id, "weather_current_ingestion"])
    psql = [
        *airflow, "exec", "-T", "metadata", "psql", "-XAt", "-v", "ON_ERROR_STOP=1",
        "-U", "airflow", "-d", "airflow", "-c",
    ]
    condition = f"dag_id = 'weather_current_ingestion' AND run_id = '{run_id}'"

    def complete():
        state = output(root, [*psql, f"SELECT state FROM dag_run WHERE {condition}"])
        if state == "failed":
            raise RuntimeError("The isolated Airflow collector or dbt validation failed")
        return state == "success"

    wait_for(complete, "the Airflow collection and dbt validation", timeout=150)
    linked_uuid = output(root, [*psql, f"""
        SELECT x.value #>> '{{}}'
        FROM task_instance t JOIN xcom_v2 x ON x.task_instance_id = t.id
        WHERE t.dag_id = 'weather_current_ingestion' AND t.run_id = '{run_id}'
              AND t.task_id = 'validate_weather_models'
              AND t.state = 'success' AND x.key = 'return_value'
    """])
    if re.fullmatch(r"[a-f0-9-]{36}", linked_uuid) is None:
        raise RuntimeError("Airflow did not record the successful ingestion UUID")
    result = postgres(
        root, weather, "weather",
        f"SELECT status || ':' || error_count FROM raw.ingestion_runs WHERE run_id = '{linked_uuid}'",
    )
    assert result == "success:0", result
    print(f"Airflow collection and dbt validation linked to ingestion {linked_uuid}.", flush=True)


def verify_restore(root, weather):
    database = "weather_restore"
    archive = root / "weather.dump"
    origin = [*weather, "exec", "-T", "postgres"]
    with archive.open("xb") as file:
        archive.chmod(0o600)
        run(root, [*origin, "pg_dump", "-U", "weather_admin", "-Fc", "weather"], stdout=file)
    run(root, [*origin, "createdb", "-U", "weather_admin", database])
    with archive.open("rb") as file:
        run(root, [
            *origin, "pg_restore", "-U", "weather_admin", "-d", database, "--single-transaction", "--exit-on-error",
        ], stdin=file)
    restored = fingerprint(root, weather, database)
    assert restored == fingerprint(root, weather, "weather"), (restored, "backup data differ")
    recorded = postgres(root, weather, database, """
        SELECT has_table_privilege('weather_reader', 'analytics.mart_pipeline_health', 'SELECT')
               AND NOT has_table_privilege('weather_reader', 'raw.weather_current', 'INSERT,UPDATE,DELETE')
               AND NOT has_function_privilege('weather_writer', 'raw.ingestion_run_active(integer,timestamptz)', 'EXECUTE')
    """)
    assert recorded == "t", "restored ownership or grants differ"
    run(root, [*weather, "run", "-T", "--rm", "--no-deps", "-e", f"PGDATABASE={database}",
               "--entrypoint", "python", "api", "-c", "from app.repository import check_readiness; check_readiness()"])
    print(f"Restoration verified, including API readiness and grants ({archive.stat().st_size} bytes).", flush=True)


def check_installation(root, project):
    meteorology = ["docker", "compose", "--env-file", ".env"]
    orchestration = [
        "docker", "compose", "--env-file", ".env", "--env-file", ".env.airflow",
        "-f", "airflow.compose.yml", "-f", "airflow.weather.compose.yml",
    ]
    run(root, ["bash", "scripts/init-env.sh"])
    run(root, ["bash", "scripts/init-airflow-env.sh"])
    slots = {
        f"WEATHER_{kind}_SCHEDULE": "0 0 29 2 *"
        for kind in ("CURRENT", "FORECAST", "AIR_QUALITY", "HISTORY", "QUALITY", "MAINTENANCE")
    }
    append_settings(root / ".env", {
        "COMPOSE_PROJECT_NAME": project, "WEATHER_API_PORT": "0",
        "WEATHER_VERSION": "check-installation",
        "WEATHER_API_IMAGE": f"{project}-api:check",
        "WEATHER_COLLECTOR_IMAGE": f"{project}-collector:check",
        "WEATHER_DBT_IMAGE": f"{project}-dbt:check",
        "WEATHER_FRONTEND_IMAGE": f"{project}-frontend:check",
    })
    append_settings(root / ".env.airflow", {
        "COMPOSE_PROJECT_NAME": f"{project}-airflow", "AIRFLOW_UI_PORT": "0",
        "WEATHER_WAREHOUSE_NETWORK": f"{project}_warehouse",
        "WEATHER_AIRFLOW_IMAGE": f"{project}-airflow-image:check", **slots,
    })
    weather_config = json.loads(output(root, ["docker", "compose", "config", "--format", "json"]))
    airflow_config = json.loads(output(root, [*orchestration, "config", "--format", "json"]))
    if weather_config["name"] != project or airflow_config["name"] != f"{project}-airflow":
        raise RuntimeError("Compose resolved a different project than the isolated installation")
    if airflow_config["networks"]["warehouse"]["name"] != f"{project}_warehouse":
        raise RuntimeError("Airflow would connect to the wrong warehouse network")

    try:
        run(root, [*meteorology, "up", "-d", "--wait", "postgres"])
        for index, flags in enumerate((["--history"], ["--forecast"], ["--air-quality"], [])):
            build = ["--build"] if index == 0 else []
            run(root, [*meteorology, "run", "-T", "--rm", *build, "collector", *flags])
        run(root, [*meteorology, "run", "-T", "--rm", "dbt", "build"])
        run(root, ["bash", "scripts/start-airflow-weather.sh"])
        run(root, [*meteorology, "--profile", "live", "up", "-d", "--build", "--wait", "api"])
        api_url = only_local_port(output(root, [*meteorology, "port", "api", "8000"]))
        airflow_url = only_local_port(output(root, [*orchestration, "port", "airflow-api", "8080"]))
        health = json.loads(request(airflow_url, "/api/v2/monitor/health"))
        assert all(health[s]["status"] == "healthy" for s in ("metadatabase", "scheduler", "dag_processor")), health
        assert json.loads(request(api_url, "/ready"))["status"] == "ready"
        registry = json.loads((root / "ingestion/config/cities.json").read_text())
        assert json.loads(request(api_url, "/api/v1/weather/current?limit=100"))["total"] == len(registry)
        assert json.loads(request(api_url, "/api/v1/analytics/availability"))["latest_day"]
        run(root, [sys.executable, "scripts/init-dashboard-airflow.py"])
        verify_airflow_cycle(root, orchestration, meteorology, f"{project}-smoke")
        run(root, [*orchestration, "stop", "airflow-scheduler"])

        legacy = root / "legacy.sqlite3"
        run(root, [sys.executable, "-m", "ingestion.weather.current", "--city", "paris", "--database", str(legacy)])
        with sqlite3.connect(f"{legacy.as_uri()}?mode=ro", uri=True) as db:
            assert db.execute("SELECT COUNT(*) FROM weather_current WHERE city_id = 'paris'").fetchone()[0] == 1
        legacy_fingerprint = hashlib.sha256(legacy.read_bytes()).digest()

        before = fingerprint(root, meteorology, "weather")
        run(root, [*meteorology, "restart", "postgres"])
        wait_for(lambda: json.loads(request(api_url, "/ready"))["status"] == "ready", "PostgreSQL restart and API")
        assert fingerprint(root, meteorology, "weather") == before
        assert hashlib.sha256(legacy.read_bytes()).digest() == legacy_fingerprint
        print("PostgreSQL contents survived a restart alongside the standalone SQLite collector.", flush=True)
        print(before, flush=True)
        verify_restore(root, meteorology)
        run(root, [*orchestration, "up", "-d", "--no-deps", "--no-recreate", "--wait", "airflow-scheduler"])
        assert only_local_port(output(root, [*orchestration, "port", "airflow-api", "8080"])) == airflow_url
        start_frontend(root, api_url)
    finally:
        for command, name in ((orchestration, f"{project}-airflow"), (meteorology, project)):
            subprocess.run(
                [*command, "-p", name, "down", "--volumes", "--remove-orphans"],
                cwd=root, env=ISOLATED_ENV, check=False,
            )
        images = [f"{project}-{suffix}:check" for suffix in ("api", "collector", "dbt", "frontend", "airflow-image")]
        subprocess.run(["docker", "image", "rm", *images], cwd=root, env=ISOLATED_ENV,
                       check=False, capture_output=True)


def main():
    project = f"weather-s61-{secrets.token_hex(5)}"
    print(f"Disposable installation {project}.", flush=True)
    with TemporaryDirectory(prefix=f"{project}-") as scratch:
        root = Path(scratch)
        for directory in SOURCE_FOLDERS:
            shutil.copytree(ROOT / directory, root / directory, ignore=IGNORE)
        for name in SOURCE_FILES:
            shutil.copy2(ROOT / name, root / name)
        check_installation(root, project)


if __name__ == "__main__":
    main()
