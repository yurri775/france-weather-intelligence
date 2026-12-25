"""Deploy A, deploy B, roll back to A and verify the data survived.

Run with ``--fixture`` in CI to use controlled data without Open-Meteo calls.
The default mode collects real Paris weather through the versioned collector.
"""

import argparse
import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
TABLES = (
    "dim_location", "weather_current", "weather_history", "forecast_snapshot",
    "forecast_hourly", "forecast_daily", "air_quality", "ingestion_runs", "open_meteo_usage",
)


def resolve(ref: str) -> str:
    sha = subprocess.run(
        ["git", "rev-parse", "--verify", f"{ref}^{{commit}}"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout.strip()
    return sha


def deploy_command(*arguments: str) -> None:
    subprocess.run([sys.executable, "scripts/deploy.py", *arguments], cwd=ROOT, check=True)


def state_for(project: str) -> dict[str, Any]:
    path = ROOT / "data/deployments" / f"{project}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def clean_env() -> dict[str, str]:
    return {
        key: value for key, value in os.environ.items()
        if not key.startswith(("COMPOSE_", "WEATHER_", "POSTGRES_", "AIRFLOW_", "OPEN_METEO_"))
    }


def psql(project: str, sha: str, query: str) -> str:
    compose = [
        "docker", "compose", "--env-file", str(ROOT / ".env"),
        "-p", project, "-f", str(ROOT / "data/releases" / sha / "docker-compose.yml"),
    ]
    result = subprocess.run(
        [*compose, "exec", "-T", "postgres", "psql", "-XAtq", "-v", "ON_ERROR_STOP=1",
         "-U", "weather_admin", "-d", "weather", "-c", query],
        cwd=ROOT, env=clean_env(), check=True, capture_output=True, text=True,
    )
    return result.stdout.strip()


def data_fingerprint(project: str, sha: str) -> str:
    queries = [
        f"SELECT '{table}', count(*), coalesce(md5(string_agg(to_jsonb(t)::text, ',' "
        f"ORDER BY to_jsonb(t)::text)), '-') FROM raw.{table} t"
        for table in TABLES
    ]
    return psql(project, sha, " UNION ALL ".join(queries) + " ORDER BY 1")


def verify_running(state: dict[str, Any], fingerprint: str) -> None:
    api = f"http://127.0.0.1:{state['ports']['api']}"
    frontend = f"http://127.0.0.1:{state['ports']['frontend']}"
    expected = state["current"]["sha"]
    with urlopen(f"{api}/version", timeout=10) as response:
        version = json.load(response)
    assert version == {"version": expected, "service": "api"}, version
    with urlopen(frontend + "/", timeout=10) as response:
        assert response.status == 200
        page = response.read().decode("utf-8", errors="replace")
    assert expected in page, "The dashboard does not display the running revision"
    with urlopen(f"{api}/api/v1/weather/current/paris", timeout=10) as response:
        current = json.load(response)
    reading = (current.get("readings") or {}).get("temperature_2m")
    assert isinstance(reading, (int, float)) and not isinstance(reading, bool), current
    current_fingerprint = data_fingerprint(state["project"], expected)
    assert current_fingerprint == fingerprint, "The warehouse contents changed during deployment"
    print(
        f"Verified {state['current']['short']}: API version {expected[:12]}, page HTTP 200, "
        f"Paris {reading} °C, warehouse fingerprint unchanged.",
        flush=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref-a", default="HEAD~1", help="First commit to deploy")
    parser.add_argument("--ref-b", default="HEAD", help="Second commit to deploy")
    parser.add_argument("--fixture", action="store_true", help="Use controlled fixture data")
    parser.add_argument("--keep", action="store_true", help="Keep the isolated stack running")
    args = parser.parse_args()

    project = f"weather-rollback-{secrets.token_hex(4)}"
    sha_a, sha_b = resolve(args.ref_a), resolve(args.ref_b)
    if sha_a == sha_b:
        raise SystemExit("A and B must be different commits")
    print(f"Rollback exercise {project}: A={sha_a} -> B={sha_b} -> A={sha_a}", flush=True)
    print(f"Data mode: {'controlled fixture' if args.fixture else 'real Open-Meteo for Paris'}", flush=True)
    started = time.monotonic()
    fingerprint: str | None = None
    success = False
    try:
        seed_options = ["--fixture-city", "paris"] if args.fixture else ["--seed-city", "paris"]
        deploy_command(
            "deploy", "--ref", sha_a, "--project", project,
            "--api-port", "0", "--frontend-port", "0",
            "--city", "paris", *seed_options,
        )
        state = state_for(project)
        fingerprint = data_fingerprint(project, sha_a)
        print("[A] Warehouse fingerprint recorded.", flush=True)
        verify_running(state, fingerprint)

        deploy_command("deploy", "--ref", sha_b, "--project", project, "--city", "paris")
        state = state_for(project)
        assert state["current"]["sha"] == sha_b and state["previous"]["sha"] == sha_a
        verify_running(state, fingerprint)

        deploy_command("rollback", "--project", project, "--city", "paris")
        state = state_for(project)
        assert state["current"]["sha"] == sha_a, state["current"]
        verify_running(state, fingerprint)
        success = True
        elapsed = time.monotonic() - started
        print(f"\nROLLBACK EXERCISE PASSED in {elapsed:.2f} s", flush=True)
        print(f"A={sha_a}", flush=True)
        print(f"B={sha_b}", flush=True)
        print(f"current={state['current']['sha']} previous={state['previous']['sha']}", flush=True)
        if args.keep:
            print(
                f"Running stack kept: API http://127.0.0.1:{state['ports']['api']} · "
                f"dashboard http://127.0.0.1:{state['ports']['frontend']}",
                flush=True,
            )
        return 0
    finally:
        if not args.keep and (ROOT / "data/deployments" / f"{project}.json").exists():
            try:
                deploy_command("cleanup", "--project", project)
            except subprocess.CalledProcessError as error:
                print(f"Attention : nettoyage incomplet de {project} ({error}).", file=sys.stderr, flush=True)
        if not success:
            print("Rollback exercise failed; state preserved in data/deployments.", file=sys.stderr, flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
