"""Restore the PostgreSQL warehouse into a separate database and measure the time.

The source database stays available. Observations, ingestion journal and reader
grants are compared inside the restored database before it is removed.
"""

import argparse
import json
import secrets
import stat
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TABLES = (
    "dim_location", "weather_current", "weather_history", "forecast_snapshot",
    "forecast_hourly", "forecast_daily", "air_quality", "ingestion_runs", "open_meteo_usage",
)
GRANTS = """
SELECT has_table_privilege('weather_reader', 'raw.weather_current', 'SELECT')
   AND has_table_privilege('weather_reader', 'raw.weather_history', 'SELECT')
   AND has_table_privilege('weather_reader', 'raw.ingestion_runs', 'SELECT')
   AND has_table_privilege('weather_reader', 'analytics.mart_pipeline_health', 'SELECT')
   AND NOT has_table_privilege('weather_reader', 'raw.weather_current', 'INSERT,UPDATE,DELETE')
   AND NOT has_table_privilege('weather_reader', 'raw.ingestion_runs', 'INSERT,UPDATE,DELETE')
"""


def compose(project: str | None) -> list[str]:
    command = ["docker", "compose"]
    if project:
        command += ["-p", project]
    return command


def run(command: list[str], *, input_bytes: bytes | None = None,
        stdout_file: Any = None, stdout_text: bool = False) -> subprocess.CompletedProcess[Any]:
    return subprocess.run(
        command, cwd=ROOT, check=True, input=input_bytes,
        stdout=stdout_file, text=stdout_text, capture_output=stdout_file is None,
    )


def psql(prefix: list[str], database: str, query: str) -> str:
    result = run([
        *prefix, "exec", "-T", "postgres", "psql", "-XAtq", "-v", "ON_ERROR_STOP=1",
        "-U", "weather_admin", "-d", database, "-c", query,
    ], stdout_text=True)
    return result.stdout.strip()


def fingerprint(prefix: list[str], database: str) -> str:
    queries = [
        f"SELECT '{table}', count(*), coalesce(md5(string_agg(to_jsonb(t)::text, ',' "
        f"ORDER BY to_jsonb(t)::text)), '-') FROM raw.{table} t"
        for table in TABLES
    ]
    return psql(prefix, database, " UNION ALL ".join(queries) + " ORDER BY 1")


def parse_counts(fingerprint_text: str) -> dict[str, int]:
    counts = {}
    for line in fingerprint_text.splitlines():
        table, count, _ = line.split("|")
        counts[table] = int(count)
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default=None, help="Compose project, defaults to the active Compose project")
    parser.add_argument("--database", default=None, help="Name of the separate test database")
    parser.add_argument("--output", type=Path, default=None, help="Write the measured proof as JSON")
    args = parser.parse_args()

    database = args.database or f"weather_restore_{secrets.token_hex(4)}"
    if not database.startswith("weather_restore_"):
        raise RuntimeError("The restore target must be a separate weather_restore_* database")
    prefix = compose(args.project)
    total_started = time.monotonic()
    created = False
    try:
        before = fingerprint(prefix, "weather")
        counts = parse_counts(before)
        if counts["weather_current"] == 0 or counts["ingestion_runs"] == 0:
            raise RuntimeError("The source warehouse needs observations and ingestion journal rows")

        with TemporaryDirectory(prefix="weather-restore-") as directory:
            archive = Path(directory) / "weather.dump"
            with archive.open("xb") as file:
                archive.chmod(stat.S_IRUSR | stat.S_IWUSR)
                dump_started = time.monotonic()
                run([*prefix, "exec", "-T", "postgres", "pg_dump",
                     "-U", "weather_admin", "-Fc", "weather"], stdout_file=file)
                dump_seconds = time.monotonic() - dump_started

            create_started = time.monotonic()
            run([*prefix, "exec", "-T", "postgres", "createdb",
                 "-U", "weather_admin", database])
            created = True
            create_seconds = time.monotonic() - create_started

            restore_started = time.monotonic()
            with archive.open("rb") as file:
                run([*prefix, "exec", "-T", "postgres", "pg_restore",
                     "-U", "weather_admin", "-d", database,
                     "--single-transaction", "--exit-on-error"], input_bytes=file.read())
            restore_seconds = time.monotonic() - restore_started
            archive_bytes = archive.stat().st_size

        after = fingerprint(prefix, database)
        if after != before:
            raise RuntimeError("Restored warehouse contents differ from the source database")

        observations = psql(prefix, database,
                            "SELECT count(*) FROM raw.weather_current")
        history = psql(prefix, database,
                       "SELECT count(*) FROM raw.weather_history")
        journal = psql(prefix, database,
                       "SELECT count(*) FROM raw.ingestion_runs")
        last_run = psql(prefix, database, """
            SELECT pipeline_name || '|' || status || '|' || records_received
            FROM raw.ingestion_runs ORDER BY started_at DESC, run_id LIMIT 1
        """)
        grants = psql(prefix, database, GRANTS)
        if grants != "t":
            raise RuntimeError("Restored weather_reader grants are not preserved")
        reader_select = psql(prefix, database, """
            SET ROLE weather_reader;
            SELECT (SELECT count(*) FROM raw.weather_current)
                   || '|' || (SELECT count(*) FROM raw.ingestion_runs)
                   || '|' || (SELECT count(*) FROM analytics.mart_pipeline_health)
        """)
        if reader_select.split("|")[:2] != [observations, journal]:
            raise RuntimeError(f"Reader role cannot read the restored observations: {reader_select!r}")
        total_seconds = time.monotonic() - total_started
        proof: dict[str, Any] = {
            "database": database,
            "archive_bytes": archive_bytes,
            "observations": {
                "weather_current": int(observations),
                "weather_history": int(history),
            },
            "ingestion_runs": int(journal),
            "last_ingestion_run": last_run,
            "reader_grants": {
                "select_current": True,
                "select_ingestion_runs": True,
                "select_analytics": True,
                "write_denied": True,
            },
            "fingerprints_match": True,
            "measured_seconds": {
                "pg_dump": round(dump_seconds, 2),
                "createdb": round(create_seconds, 2),
                "pg_restore": round(restore_seconds, 2),
                "total": round(total_seconds, 2),
            },
        }
        print(f"Base de restauration séparée : {database} ({archive_bytes} octets)", flush=True)
        print(f"Observations restaurées : {observations} relevés actuels, {history} heures ERA5", flush=True)
        print(f"Journal d’ingestion restauré : {journal} exécutions · dernière : {last_run}", flush=True)
        print(f"Droits weather_reader : lecture observations/journal/analytics={grants}, écriture refusée", flush=True)
        print("Empreintes des neuf tables brutes identiques à la base source.", flush=True)
        print(
            "Durée mesurée : "
            f"pg_dump {dump_seconds:.2f} s · createdb {create_seconds:.2f} s · "
            f"pg_restore {restore_seconds:.2f} s · total {total_seconds:.2f} s",
            flush=True,
        )
        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(proof, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return 0
    finally:
        if created:
            subprocess.run(
                [*prefix, "exec", "-T", "postgres", "dropdb", "--if-exists",
                 "-U", "weather_admin", database],
                cwd=ROOT, check=False, capture_output=True,
            )


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"Erreur : {error}", file=sys.stderr)
        raise SystemExit(1) from error
