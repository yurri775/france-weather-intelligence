"""Verify API boundaries and password rotation in a disposable PostgreSQL cluster."""

import json
import os
import secrets
import stat
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
ROLES = {
    "weather_admin": "POSTGRES_PASSWORD",
    "weather_reader": "WEATHER_READER_PASSWORD",
    "weather_writer": "WEATHER_WRITER_PASSWORD",
    "weather_dbt": "WEATHER_DBT_PASSWORD",
}
ENVIRONMENT = {
    key: value for key, value in os.environ.items()
    if not key.startswith(("COMPOSE_", "POSTGRES_", "WEATHER_"))
}
HTTP_GUARDS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}

ROLE_CHECK = """
SELECT NOT has_table_privilege('weather_reader', 'raw.weather_current', 'INSERT,UPDATE,DELETE')
   AND has_table_privilege('weather_reader', 'raw.weather_current', 'SELECT')
   AND has_table_privilege('weather_reader', 'analytics.mart_current_weather', 'SELECT')
   AND NOT has_schema_privilege('weather_reader', 'analytics', 'CREATE')
   AND has_column_privilege('weather_writer', 'raw.weather_current', 'readings', 'UPDATE')
   AND NOT has_column_privilege('weather_writer', 'raw.weather_current', 'valid_at', 'UPDATE')
   AND NOT has_table_privilege('weather_writer', 'raw.weather_current', 'DELETE')
   AND NOT has_schema_privilege('weather_writer', 'analytics', 'CREATE')
   AND has_schema_privilege('weather_dbt', 'analytics', 'CREATE')
   AND NOT has_table_privilege('weather_dbt', 'raw.weather_current', 'INSERT,UPDATE,DELETE')
   AND NOT has_function_privilege('weather_writer', 'raw.ingestion_run_active(integer,timestamptz)', 'EXECUTE')
   AND NOT EXISTS (
       SELECT 1 FROM pg_roles WHERE rolname IN ('weather_reader', 'weather_writer', 'weather_dbt')
             AND (rolsuper OR rolcreaterole OR rolcreatedb)
   )
"""


def run(argv, **kwargs):
    return subprocess.run(argv, cwd=ROOT, env=ENVIRONMENT, text=True, check=True, **kwargs)


def output(argv, **kwargs):
    return run(argv, capture_output=True, **kwargs).stdout.strip()


def http(base, path, *, method="GET", headers=None):
    request = Request(f"{base}{path}", method=method, headers=headers or {})
    try:
        result = urlopen(request, timeout=5)
    except HTTPError as error:
        result = error
    with result:
        return result.status, result.headers, result.read()


def localhost_url(port):
    if not port.startswith("127.0.0.1:"):
        raise RuntimeError("The test API was not published on localhost")
    return f"http://{port}"


def wait_ready(base):
    for _ in range(50):
        try:
            if http(base, "/ready")[0] == 200:
                return
        except (URLError, ConnectionError):
            pass
        time.sleep(1)
    raise RuntimeError("Test API is not ready")


def check_http_guards(base):
    address = "https://unrelated.example"
    allowed = http(base, "/api/v1/cities", headers={"Origin": address})
    assert allowed[0] == 200
    preflight = http(base, "/api/v1/cities", method="OPTIONS", headers={
        "Origin": address, "Access-Control-Request-Method": "GET",
    })
    assert preflight[0] == 405
    for result in (allowed, preflight):
        assert result[1].get("Access-Control-Allow-Origin") is None
        assert result[1].get("Access-Control-Allow-Credentials") is None
    invalid = (
        "/api/v1/cities?limit=101",
        "/api/v1/cities?offset=-1",
        "/api/v1/weather/current/Bad!",
        "/api/v1/weather/compare?city_id=paris&city_id=paris",
        "/api/v1/analytics/national?start=2026-01-03&end=2026-01-01",
    )
    for path in invalid:
        assert http(base, path)[0] == 422, path
    assert http(base, "/api/v1/cities", method="POST")[0] == 405
    oversized = http(base, f"/api/v1/cities?q={'a' * 4096}")
    assert oversized[0] == 414
    for result in (allowed, preflight, oversized, http(base, invalid[0])):
        for header, expected in HTTP_GUARDS.items():
            assert result[1].get(header) == expected
        assert "frame-ancestors 'none'" in result[1].get("Content-Security-Policy", "")
    print("CORS, read-only HTTP surface, input bounds and security headers verified.", flush=True)


def tcp_psql(compose, role, password, query):
    client = [
        *compose, "exec", "-T", "postgres", "sh", "-ec",
        'IFS= read -r PGPASSWORD; export PGPASSWORD; exec psql -w -XAtq -v ON_ERROR_STOP=1 "$@"',
        "fixture", "-h", "postgres", "-U", role, "-d", "weather", "-c", query,
    ]
    return subprocess.run(
        client, cwd=ROOT, env=ENVIRONMENT, text=True, input=password + "\n", capture_output=True, check=False,
    )


def write_env(path, project, credentials):
    requested = {
        "WEATHER_API_PORT": "0", "WEATHER_VERSION": "security-check",
        "WEATHER_API_IMAGE": f"{project}-api:security",
        "WEATHER_COLLECTOR_IMAGE": f"{project}-collector:security",
        "WEATHER_DBT_IMAGE": f"{project}-dbt:security",
        "WEATHER_FRONTEND_IMAGE": f"{project}-frontend:security",
        **credentials,
    }
    with open(path, "w", opener=lambda name, flags: os.open(name, flags, 0o600)) as file:
        for key, value in requested.items():
            file.write(f"{key}={value}\n")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert len(set(credentials.values())) == len(ROLES)


def verify_rotation(compose, path, project, credentials):
    for role, key in ROLES.items():
        first = tcp_psql(compose, role, credentials[key], "SELECT current_user")
        assert first.returncode == 0 and first.stdout.strip() == role, role
    reader = tcp_psql(compose, "weather_reader", credentials["WEATHER_READER_PASSWORD"],
                      "UPDATE raw.weather_current SET readings = '{}' WHERE false")
    assert reader.returncode != 0 and "permission denied" in reader.stderr
    writer = tcp_psql(compose, "weather_writer", credentials["WEATHER_WRITER_PASSWORD"],
                      "UPDATE raw.weather_current SET readings = '{}' WHERE false")
    assert writer.returncode == 0

    replacement = {key: secrets.token_hex(32) for key in credentials}
    statements = "\n".join(f"ALTER ROLE {role} PASSWORD '{replacement[key]}';" for role, key in ROLES.items())
    # Use stdin so rotation credentials do not appear in argv.
    run([
        *compose, "exec", "-T", "postgres", "psql", "-Xq", "-v", "ON_ERROR_STOP=1",
        "-U", "weather_admin", "-d", "weather",
    ], input=f"BEGIN;\n{statements}\nCOMMIT;\n", capture_output=True)
    for role, key in ROLES.items():
        before = tcp_psql(compose, role, credentials[key], "SELECT current_user")
        after = tcp_psql(compose, role, replacement[key], "SELECT current_user")
        assert before.returncode != 0 and "password authentication failed" in before.stderr, role
        assert after.returncode == 0 and after.stdout.strip() == role, role
    write_env(path, project, replacement)
    print("All four PostgreSQL passwords rotated in the disposable cluster.", flush=True)


def check_stack(root, project):
    path = root / ".env"
    credentials = {key: secrets.token_hex(32) for key in ROLES.values()}
    write_env(path, project, credentials)
    compose = ["docker", "compose", "--env-file", str(path), "-p", project]
    api_compose = [*compose, "--profile", "live"]
    api_port = [*api_compose, "port", "api", "8000"]
    quota_container = f"{project}-rate"
    try:
        specification = json.loads(output([*api_compose, "config", "--format", "json"]))
        assert specification["name"] == project
        assert specification["networks"]["warehouse"]["internal"]
        assert not specification["services"]["postgres"].get("ports")
        assert specification["services"]["api"]["ports"][0]["host_ip"] == "127.0.0.1"
        assert "ALL" in specification["services"]["api"]["cap_drop"]
        assert "no-new-privileges:true" in specification["services"]["api"]["security_opt"]

        run([*compose, "up", "-d", "--wait", "postgres"])
        run([*compose, "run", "-T", "--rm", "--no-deps", "dbt", "run"])
        run([*api_compose, "up", "-d", "--build", "--wait", "api"])
        api = localhost_url(output(api_port))
        wait_ready(api)
        check_http_guards(api)
        access = output([
            *compose, "exec", "-T", "postgres", "psql", "-XAtq", "-U", "weather_admin", "-d", "weather",
            "-c", ROLE_CHECK,
        ])
        assert access == "t", "Unexpected service role grants"

        run([
            *api_compose, "run", "-d", "--no-deps", "--name", quota_container,
            "-e", "WEATHER_API_REQUESTS_PER_MINUTE=2", "-p", "127.0.0.1::8000", "api",
        ], capture_output=True)
        quota = localhost_url(output(["docker", "port", quota_container, "8000/tcp"]))
        wait_ready(quota)
        answers = [http(quota, "/api/v1/cities") for _ in range(6)]
        limited = [response for response in answers if response[0] == 429]
        assert limited and all(1 <= int(item[1]["Retry-After"]) <= 60 for item in limited)
        print("Request-rate limit returned 429 and Retry-After.", flush=True)

        verify_rotation(compose, path, project, credentials)
        run([*api_compose, "up", "-d", "--no-deps", "--force-recreate", "--wait", "api"])
        check_http_guards(localhost_url(output(api_port)))
        run([*compose, "run", "-T", "--rm", "--no-deps", "dbt", "run"])
        print("The API and dbt reconnected after rotation.", flush=True)
    finally:
        subprocess.run(["docker", "rm", "-f", quota_container], cwd=ROOT, check=False, capture_output=True)
        run([*api_compose, "down", "--volumes", "--remove-orphans", "--rmi", "local"])
        subprocess.run([
            "docker", "image", "rm",
            *(f"{project}-{suffix}:security" for suffix in ("api", "collector", "dbt", "frontend")),
        ], cwd=ROOT, check=False, capture_output=True)


def main():
    for name in (".env", ".env.airflow", "frontend/.env.local"):
        path = ROOT / name
        assert subprocess.run(["git", "check-ignore", "-q", name], cwd=ROOT, check=False).returncode == 0, name
        if path.exists():
            assert stat.S_IMODE(path.stat().st_mode) & 0o077 == 0, name
    project = f"weather-s63-{secrets.token_hex(5)}"
    print(f"Disposable security stack {project}.", flush=True)
    with TemporaryDirectory(prefix=project + "-") as directory:
        check_stack(Path(directory), project)


if __name__ == "__main__":
    main()
