"""Build images tagged with a Git commit, deploy them and roll back.

Every image receives an OCI revision label, the Compose project is isolated by
name, and the running API and dashboard expose the deployed revision. The
warehouse volume is reused across deployments so data survives a rollback.
"""

import argparse
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
STATE_ROOT = ROOT / "data/deployments"
RELEASE_ROOT = ROOT / "data/releases"
DEFAULT_PROJECT = "france-weather-intelligence"
IMAGE_NAMES = {
    "api": "france-weather-intelligence-api",
    "collector": "france-weather-intelligence-collector",
    "dbt": "france-weather-intelligence-dbt",
    "frontend": "france-weather-intelligence-frontend",
}
SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def resolve_commit(ref: str) -> str:
    result = subprocess.run(
        ["git", "rev-parse", "--verify", f"{ref}^{{commit}}"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    sha = result.stdout.strip()
    if result.returncode != 0 or SHA_PATTERN.fullmatch(sha) is None:
        raise RuntimeError(f"Cannot resolve Git commit {ref!r}: {result.stderr.strip()}")
    return sha


def state_path(project: str) -> Path:
    return STATE_ROOT / f"{project}.json"


def load_state(project: str) -> dict[str, Any] | None:
    path = state_path(project)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def save_state(project: str, state: dict[str, Any]) -> Path:
    path = state_path(project)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def isolated_env() -> dict[str, str]:
    env = {
        key: value for key, value in os.environ.items()
        if not key.startswith(("COMPOSE_", "WEATHER_", "POSTGRES_", "AIRFLOW_", "OPEN_METEO_"))
    }
    env["NEXT_TELEMETRY_DISABLED"] = "1"
    return env


def ensure_env_file() -> Path:
    path = ROOT / ".env"
    if not path.exists():
        subprocess.run(["bash", "scripts/init-env.sh"], cwd=ROOT, check=True)
    return path


def image_tags(sha: str) -> dict[str, str]:
    short = sha[:12]
    return {key: f"{name}:{short}" for key, name in IMAGE_NAMES.items()}


def release_context(sha: str) -> Path:
    target = RELEASE_ROOT / sha
    marker = target / ".release-sha"
    if marker.exists() and marker.read_text(encoding="utf-8").strip() == sha:
        return target
    if target.exists():
        raise RuntimeError(f"Release directory {target} exists without the expected marker")
    target.mkdir(parents=True)
    archive = subprocess.run(
        ["git", "archive", "--format=tar", sha],
        cwd=ROOT, check=True, capture_output=True,
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
        bundle.extractall(target, filter="data")
    marker.write_text(sha + "\n", encoding="utf-8")
    return target


def compose_env(sha: str, project: str, api_port: int, frontend_port: int) -> dict[str, str]:
    env = isolated_env()
    env.update({
        "COMPOSE_PROJECT_NAME": project,
        "WEATHER_VERSION": sha,
        "WEATHER_API_PORT": str(api_port),
        "WEATHER_FRONTEND_PORT": str(frontend_port),
        **{f"WEATHER_{key.upper()}_IMAGE": tag for key, tag in image_tags(sha).items()},
    })
    return env


def compose_command(context: Path, project: str) -> list[str]:
    return [
        "docker", "compose", "--env-file", str(ROOT / ".env"),
        "-p", project, "-f", str(context / "docker-compose.yml"),
    ]


def run(command: list[str], env: dict[str, str], *, capture: bool = False, input_text: str | None = None):
    options: dict[str, Any] = {
        "cwd": ROOT, "env": env, "check": True, "capture_output": capture,
    }
    if capture or input_text is not None:
        options["text"] = True
    if input_text is not None:
        options["input"] = input_text
    return subprocess.run(command, **options)


def output(command: list[str], env: dict[str, str]) -> str:
    return run(command, env, capture=True).stdout.strip()


def images_ready(sha: str) -> bool:
    for tag in image_tags(sha).values():
        result = subprocess.run(
            ["docker", "image", "inspect", "--format",
             '{{index .Config.Labels "org.opencontainers.image.revision"}}', tag],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        if result.returncode != 0 or result.stdout.strip() != sha:
            return False
    return True


def http_get(url: str, timeout: float = 10) -> tuple[int, dict[str, str], bytes]:
    request = Request(url)
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.status, {k.lower(): v for k, v in response.headers.items()}, response.read()
    except HTTPError as error:
        with error:
            return error.code, {k.lower(): v for k, v in error.headers.items()}, error.read()


def wait_http(url: str, timeout: float = 30) -> tuple[int, dict[str, str], bytes]:
    deadline = time.monotonic() + timeout
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            return http_get(url)
        except (URLError, OSError) as error:
            last_error = error
            time.sleep(1)
    raise RuntimeError(f"Timed out waiting for {url}: {last_error}")


def published_port(compose: list[str], env: dict[str, str], service: str, internal: int) -> int:
    address = output([*compose, "port", service, str(internal)], env)
    match = re.fullmatch(r"127\.0\.0\.1:(\d+)", address)
    if match is None:
        raise RuntimeError(f"Unexpected published address for {service}: {address!r}")
    return int(match.group(1))


def sql_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def seed_fixture(compose: list[str], env: dict[str, str], city_id: str) -> None:
    cities = json.loads((ROOT / "ingestion/config/cities.json").read_text(encoding="utf-8"))
    if city_id not in {city["id"] for city in cities}:
        raise RuntimeError(f"Unknown fixture city {city_id!r}")
    locations = ",\n".join(
        f"({sql_quote(city['id'])}, {sql_quote(city['city'])}, {sql_quote(city['region'])}, "
        f"{float(city['latitude'])}, {float(city['longitude'])}, {sql_quote(city['timezone'])}, true)"
        for city in cities
    )
    readings = json.dumps({
        "temperature_2m": 12.3, "apparent_temperature": 10.8, "relative_humidity_2m": 70,
        "precipitation": 0.0, "rain": 0.0, "snowfall": 0.0, "weather_code": 1,
        "cloud_cover": 25, "surface_pressure": 1015.0, "wind_speed_10m": 8.4,
        "wind_direction_10m": 220, "wind_gusts_10m": 14.0,
    })
    statement = f"""
BEGIN;
INSERT INTO raw.dim_location
    (location_id, city, region, latitude, longitude, timezone, active)
VALUES
{locations}
ON CONFLICT (location_id) DO UPDATE SET
    city = EXCLUDED.city, region = EXCLUDED.region, latitude = EXCLUDED.latitude,
    longitude = EXCLUDED.longitude, timezone = EXCLUDED.timezone, active = true;

INSERT INTO raw.weather_current
    (location_id, valid_at, retrieved_at, source, interval_seconds, readings)
VALUES ({sql_quote(city_id)}, date_trunc('minute', now()) - interval '2 minutes', now(),
        'https://api.open-meteo.com/v1/forecast', 900, {sql_quote(readings)}::jsonb)
ON CONFLICT (location_id, valid_at, source) DO UPDATE SET
    interval_seconds = EXCLUDED.interval_seconds, retrieved_at = EXCLUDED.retrieved_at,
    readings = EXCLUDED.readings;

INSERT INTO raw.ingestion_runs
    (run_id, pipeline_name, started_at, finished_at, status, records_received,
     records_inserted, cities_requested, cities_succeeded, error_count, owner_start)
VALUES (gen_random_uuid(), 'weather_current_ingestion', now() - interval '1 minute', now(),
        'success', 1, 1, 1, 1, 0, now());
COMMIT;
"""
    run([
        *compose, "exec", "-T", "postgres", "psql", "-Xq", "-v", "ON_ERROR_STOP=1",
        "-U", "weather_admin", "-d", "weather",
    ], env, input_text=statement)
    print(f"Fixture data inserted for {city_id} (controlled CI test data).", flush=True)


def seed_real(compose: list[str], env: dict[str, str], city_id: str) -> None:
    for flags in ([], ["--forecast"], ["--air-quality"], ["--history"]):
        print(f"Collecting Open-Meteo data for {city_id}: {' '.join(flags) or 'current'}...", flush=True)
        run([
            *compose, "--profile", "tools", "run", "-T", "--rm", "--no-deps",
            "collector", "--city", city_id, *flags,
        ], env)


def smoke(sha: str, api_port: int, frontend_port: int, city_id: str | None) -> dict[str, Any]:
    api = f"http://127.0.0.1:{api_port}"
    front = f"http://127.0.0.1:{frontend_port}"
    status, headers, body = wait_http(f"{api}/version")
    if status != 200:
        raise RuntimeError(f"API /version returned HTTP {status}")
    version = json.loads(body)
    if version != {"version": sha, "service": "api"}:
        raise RuntimeError(f"API reports {version!r}, expected revision {sha}")
    if headers.get("x-weather-version") != sha:
        raise RuntimeError("API X-Weather-Version header does not match the deployed commit")
    for path, expected in (("/health", "ok"), ("/ready", "ready")):
        code, _, payload = wait_http(api + path)
        if code != 200 or json.loads(payload).get("status") != expected:
            raise RuntimeError(f"API {path} did not report {expected}")
    page_status, _, page = wait_http(front + "/")
    page_text = page.decode("utf-8", errors="replace")
    if page_status != 200 or "overview-temperature" not in page_text:
        raise RuntimeError(f"Dashboard did not render (HTTP {page_status})")
    if sha not in page_text:
        raise RuntimeError("Dashboard page does not display the deployed revision")
    labels = {}
    for key, tag in image_tags(sha).items():
        label = output([
            "docker", "image", "inspect", "--format",
            '{{index .Config.Labels "org.opencontainers.image.revision"}}', tag,
        ], isolated_env())
        if label != sha:
            raise RuntimeError(f"Image {tag} has revision label {label!r}")
        labels[key] = tag
    result: dict[str, Any] = {"api_version": version["version"], "page_status": page_status, "images": labels}
    if city_id:
        code, _, payload = wait_http(f"{api}/api/v1/weather/current/{city_id}")
        if code != 200:
            raise RuntimeError(f"API city request for {city_id} returned HTTP {code}")
        current = json.loads(payload)
        readings = current.get("readings") or {}
        temperature = readings.get("temperature_2m")
        if isinstance(temperature, bool) or not isinstance(temperature, (int, float)):
            raise RuntimeError(f"API city response has no numeric temperature: {current}")
        result.update({
            "city": city_id,
            "temperature_c": temperature,
            "status": current.get("status"),
            "valid_at": current.get("valid_at"),
        })
    return result


def deploy_version(
    sha: str,
    ref: str,
    project: str,
    *,
    api_port: int | None,
    frontend_port: int | None,
    seed_city: str | None,
    fixture_city: str | None,
    city_id: str | None,
    rebuild: bool,
    action: str,
) -> dict[str, Any]:
    started = time.monotonic()
    state = load_state(project)
    if state is not None:
        port_config = state.get("port_config", state["ports"])
        api_port = int(port_config["api"])
        frontend_port = int(port_config["frontend"])
    else:
        api_port = 8001 if api_port is None else api_port
        frontend_port = 3000 if frontend_port is None else frontend_port
    port_config = {"api": api_port, "frontend": frontend_port}

    ensure_env_file()
    context = release_context(sha)
    compose = compose_command(context, project)
    env = compose_env(sha, project, api_port, frontend_port)
    print(f"Deploy {action}: revision {sha} (ref {ref}) on project {project}", flush=True)

    if not rebuild and images_ready(sha):
        print(f"Reusing versioned images for {sha[:12]}.", flush=True)
    else:
        print(f"Building images tagged with {sha[:12]}...", flush=True)
        run([*compose, "--profile", "tools", "--profile", "live", "build",
             "api", "collector", "dbt", "frontend"], env)

    run([*compose, "up", "-d", "--wait", "postgres"], env)
    if fixture_city:
        seed_fixture(compose, env, fixture_city)
    elif seed_city:
        seed_real(compose, env, seed_city)
    print(f"Applying dbt models from {sha[:12]}...", flush=True)
    run([*compose, "--profile", "tools", "run", "-T", "--rm", "--no-deps", "dbt", "run"], env)
    run([
        *compose, "--profile", "live", "up", "-d", "--wait", "--wait-timeout", "240",
        "api", "frontend",
    ], env)
    if api_port == 0:
        api_port = published_port(compose, env, "api", 8000)
    if frontend_port == 0:
        frontend_port = published_port(compose, env, "frontend", 3000)
    verification = smoke(sha, api_port, frontend_port, city_id)
    elapsed = time.monotonic() - started

    previous = state.get("current") if state else None
    history = list(state.get("history", [])) if state else []
    history.append({
        "at": now(), "action": action, "revision": sha,
        "previous": previous.get("sha") if previous else None,
        "seconds": round(elapsed, 2),
    })
    record = {
        "sha": sha, "short": sha[:12], "ref": ref,
        "deployed_at": now(), "images": image_tags(sha),
    }
    new_state = {
        "project": project,
        "port_config": port_config,
        "ports": {"api": api_port, "frontend": frontend_port},
        "current": record,
        "previous": previous,
        "history": history,
        "verification": verification,
    }
    path = save_state(project, new_state)
    print(f"Revision {sha} is running: API http://127.0.0.1:{api_port} · dashboard http://127.0.0.1:{frontend_port}")
    print(f"Verified API version {verification['api_version']}, page HTTP {verification['page_status']}"
          + (f", {verification['city']} {verification['temperature_c']} °C ({verification['status']})"
             if city_id else ""))
    if previous:
        print(f"Previous revision recorded for rollback: {previous['short']}")
    print(f"Deployment took {elapsed:.2f} s; state saved to {path.relative_to(ROOT)}.", flush=True)
    return new_state


def rollback(project: str, *, city_id: str | None, rebuild: bool) -> dict[str, Any]:
    state = load_state(project)
    if state is None:
        raise RuntimeError(f"No deployment state found for project {project!r}")
    previous = state.get("previous")
    if not previous:
        raise RuntimeError(f"No previous revision recorded for project {project!r}")
    return deploy_version(
        previous["sha"], previous.get("ref", previous["sha"]), project,
        api_port=None, frontend_port=None, seed_city=None, fixture_city=None,
        city_id=city_id, rebuild=rebuild, action="rollback",
    )


def cleanup(project: str) -> None:
    state = load_state(project)
    if state is None:
        raise RuntimeError(f"No deployment state found for project {project!r}")
    sha = state["current"]["sha"]
    context = release_context(sha)
    compose = compose_command(context, project)
    env = compose_env(sha, project, state["ports"]["api"], state["ports"]["frontend"])
    run([*compose, "--profile", "live", "down", "--volumes", "--remove-orphans"], env)
    print(f"Removed containers and volumes of project {project}.", flush=True)


def status(project: str) -> int:
    state = load_state(project)
    if state is None:
        print(f"No deployment state for project {project!r}.")
        return 1
    print(json.dumps(state, indent=2, ensure_ascii=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    deploy = commands.add_parser("deploy", help="Build and deploy a Git revision")
    deploy.add_argument("--ref", default="HEAD", help="Git ref or commit to deploy")
    deploy.add_argument("--project", default=DEFAULT_PROJECT)
    deploy.add_argument("--api-port", type=int, default=None)
    deploy.add_argument("--frontend-port", type=int, default=None)
    deploy.add_argument("--city", default=None, help="City checked after deployment")
    seed = deploy.add_mutually_exclusive_group()
    seed.add_argument("--seed-city", default=None, help="Collect real Open-Meteo data for this city")
    seed.add_argument("--fixture-city", default=None, help="Insert controlled fixture data for this city")
    deploy.add_argument("--rebuild", action="store_true")

    back = commands.add_parser("rollback", help="Redeploy the previous recorded revision")
    back.add_argument("--project", default=DEFAULT_PROJECT)
    back.add_argument("--city", default=None)
    back.add_argument("--rebuild", action="store_true")

    clean = commands.add_parser("cleanup", help="Remove an isolated project's containers and volumes")
    clean.add_argument("--project", required=True)

    show = commands.add_parser("status", help="Show the recorded deployment state")
    show.add_argument("--project", default=DEFAULT_PROJECT)

    args = parser.parse_args(argv)
    if args.command == "deploy":
        sha = resolve_commit(args.ref)
        deploy_version(
            sha, args.ref, args.project,
            api_port=args.api_port, frontend_port=args.frontend_port,
            seed_city=args.seed_city, fixture_city=args.fixture_city,
            city_id=args.city, rebuild=args.rebuild, action="deploy",
        )
    elif args.command == "rollback":
        rollback(args.project, city_id=args.city, rebuild=args.rebuild)
    elif args.command == "cleanup":
        cleanup(args.project)
    else:
        return status(args.project)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:  # keep CLI failures concise
        print(f"Error: {error}", file=sys.stderr)
        raise SystemExit(1) from error
