"""Exercise budget concurrency and interrupted history against disposable PostgreSQL."""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier
from unittest.mock import Mock, patch

import psycopg

from ingestion.weather.current import OpenMeteo
from ingestion.weather.history import utc_start
from ingestion.weather.postgres import main
from ingestion.weather.quota import DatabaseBudget, QuotaExceeded

CITY = {"id": "paris"}
QUERY = "latitude=48.86&longitude=2.35&forecast_days=1&hourly=temperature_2m"
ARCHIVE_ARGS = [
    "collector", "--history", "--city", "paris",
    "--start", "2026-01-01", "--end", "2026-01-16",
]


def quota_attempt(barrier, requests):
    with psycopg.connect(autocommit=True) as db:
        budget = DatabaseBudget(db, (100, 10000, 10000, 10000))
        connection = Mock()
        response = connection.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps({"ok": True}).encode()
        client = OpenMeteo(reserve=budget.reserve)
        client.connection = connection
        barrier.wait(timeout=10)
        try:
            assert client.request(CITY, QUERY) == {"ok": True}
        except QuotaExceeded as exc:
            connection.request.assert_not_called()
            return exc.resume_at
        finally:
            client.close()
        connection.request.assert_called_once()
        requests.append(1)
        return None


def check_quota(db):
    barrier = Barrier(2)
    requests = []
    with ThreadPoolExecutor(max_workers=2) as workers:
        futures = [workers.submit(quota_attempt, barrier, requests) for _ in range(2)]
        results = [future.result(timeout=15) for future in futures]
    minute, units, attempts = db.execute(
        "SELECT minute, units, attempts FROM raw.open_meteo_usage"
    ).fetchone()
    assert requests == [1] and (units, attempts) == (100, 1)
    assert results.count(None) == 1
    assert next(result for result in results if result) == minute + timedelta(minutes=2)
    print("Concurrent collectors: one reservation, one request, correct retry deadline.")


def archive_fixture(client, city, first, last):
    return [
        (utc_start(first) + timedelta(hours=hour), {"temperature_2m": 10})
        for hour in range(((last - first).days + 1) * 24)
    ]


def abort_second_window(client, city, first, last):
    if first != date(2026, 1, 1):
        os._exit(75)
    return archive_fixture(client, city, first, last)


def run_archive(fetch):
    with (
        patch.object(sys, "argv", ARCHIVE_ARGS),
        patch("ingestion.weather.history.fetch_archive", side_effect=fetch) as upstream,
    ):
        result = main()
        return result, upstream


def check_history(db):
    interrupted = subprocess.run([sys.executable, __file__, "interrupt"], timeout=20)
    assert interrupted.returncode == 75
    assert db.execute("SELECT count(*) FROM raw.weather_history").fetchone() == (336,)
    assert db.execute("SELECT status, records_inserted FROM raw.ingestion_runs").fetchone() == (
        "running", 336,
    )
    result, upstream = run_archive(archive_fixture)
    assert result == 0
    upstream.assert_called_once()
    assert upstream.call_args.args[2:] == (date(2026, 1, 15), date(2026, 1, 16))
    assert db.execute("""
        SELECT status, records_inserted FROM raw.ingestion_runs ORDER BY started_at
    """).fetchall() == [("interrupted", 336), ("success", 48)]
    assert db.execute("SELECT count(*) FROM raw.weather_history").fetchone() == (384,)
    db.execute("""
        INSERT INTO raw.weather_history
            (location_id, valid_at, retrieved_at, source, model, interval_seconds, readings)
        VALUES ('paris', now() - interval '3 hours', now(), 'fixture', 'era5', 3600, '{}')
    """)
    print("Interrupted backfill: 336 committed hours retained, 48 missing hours recovered.")


if __name__ == "__main__":
    with psycopg.connect(autocommit=True) as db:
        assert db.info.dbname.startswith("weather_test_runs_")
        if sys.argv[1:] == ["interrupt"]:
            run_archive(abort_second_window)
            raise AssertionError("Expected an abrupt stop")
        if sys.argv[1:] == ["quota-resume"]:
            DatabaseBudget(db, (100, 10000, 10000, 10000)).reserve(QUERY)
            assert db.execute("SELECT sum(attempts) FROM raw.open_meteo_usage").fetchone() == (2,)
            print("Quota reservation succeeded after the old minute bucket expired.")
        else:
            assert not sys.argv[1:]
            check_quota(db)
            check_history(db)
