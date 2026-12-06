"""Integration checks with synthetic upstream responses and a disposable PostgreSQL DB."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import UTC, date, datetime
from unittest.mock import patch

import psycopg

from ingestion.weather.current import CONFIG
from ingestion.weather.postgres import main, store_sample
from ingestion.weather.quota import QuotaExceeded

FIELDS = """status, records_received, records_inserted, records_updated,
            records_unchanged, cities_succeeded, error_count,
            finished_at >= started_at"""


def verify(db, args, fixture, effects, expected_code, expected, table, count):
    with patch.object(sys, "argv", ["collector", *args]), patch(fixture, side_effect=effects):
        assert main() == expected_code
    row = db.execute(f"SELECT {FIELDS} FROM raw.ingestion_runs ORDER BY started_at DESC LIMIT 1").fetchone()
    assert row == (*expected, True), (row, expected)
    assert db.execute(f"SELECT count(*) FROM raw.{table}").fetchone()[0] == count
    print(table, row)


def check_city_extension(db):
    city = {
        "id": "angers", "city": "Angers", "region": "Pays de la Loire",
        "latitude": 47.4784, "longitude": -0.5632, "timezone": "Europe/Paris",
    }
    registry = json.loads(CONFIG.read_text(encoding="utf-8"))
    assert all(item["id"] != city["id"] for item in registry)
    with TemporaryDirectory() as directory:
        config = Path(directory) / "cities.json"
        config.write_text(json.dumps([*registry, city]), encoding="utf-8")
        args = ["collector", "--config", str(config), "--city", city["id"]]
        sample = ("2026-01-02T10:00:00+00:00", 900, {"temperature_2m": 8})
        with patch.object(sys, "argv", args), patch(
            "ingestion.weather.postgres.OpenMeteo.current", return_value=sample
        ) as upstream:
            assert main() == 0
            upstream.assert_called_once_with(city)
    saved = db.execute("""
        SELECT l.city, l.region, l.latitude, l.longitude, l.timezone, w.readings
        FROM raw.dim_location l JOIN raw.weather_current w USING (location_id)
        WHERE l.location_id = %s
    """, (city["id"],)).fetchall()
    assert saved == [("Angers", city["region"], city["latitude"], city["longitude"],
                      city["timezone"], sample[2])]
    print("Registry extension verified: Angers and its test sample persisted.")


def check_provenance_after_outage(db):
    provenance = [
        ([], "weather_current", "source", "https://api.open-meteo.com/v1/forecast"),
        (["--forecast"], "forecast_snapshot", "source", "https://api.open-meteo.com/v1/forecast"),
        (["--history", "--start", "2026-01-01", "--end", "2026-01-01"],
         "weather_history", "model", "era5"),
        (["--air-quality"], "air_quality", "domain", "cams_europe"),
    ]
    for options, table, column, expected in provenance:
        rows = db.execute(f"SELECT * FROM raw.{table} ORDER BY 1, 2").fetchall()
        before = db.execute(f"SELECT DISTINCT {column} FROM raw.{table}").fetchall()
        assert before == [(expected,)], (table, before)
        args = ["collector", "--city", "paris", *options]
        with (
            patch.object(sys, "argv", args),
            patch("ingestion.weather.current.http.client.HTTPSConnection") as connector,
            patch("ingestion.weather.current.time.sleep"),
        ):
            connector.return_value.getresponse.side_effect = TimeoutError
            assert main() == 1
            assert connector.return_value.getresponse.call_count == 3
        assert db.execute(f"SELECT * FROM raw.{table} ORDER BY 1, 2").fetchall() == rows
        print(f"{table}: provenance confirmed; valid data retained after three timeouts.")


def check():
    with psycopg.connect(autocommit=True) as db:
        assert db.info.dbname.startswith("weather_test_runs_")
        fixture = "ingestion.weather.postgres.OpenMeteo.current"
        test_args = ["--city", "paris", "--city", "lille"]
        stamp = "2026-01-01T10:00:00+00:00"
        sample = (stamp, 900, {"temperature_2m": 10})
        verify(db, test_args, fixture, [sample, sample], 0,
               ("success", 2, 2, 0, 0, 2, 0), "weather_current", 2)
        verify(db, test_args, fixture, [sample, sample], 0,
               ("success", 2, 0, 0, 2, 2, 0), "weather_current", 2)
        before_revision = db.execute("""
            SELECT retrieved_at FROM raw.weather_current WHERE location_id = 'paris' AND valid_at = %s
        """, (stamp,)).fetchone()[0]
        revised = (stamp, 900, {"temperature_2m": 10.4, "apparent_temperature": 7.8})
        verify(db, ["--city", "paris"], fixture, [revised], 0,
               ("success", 1, 0, 1, 0, 1, 0), "weather_current", 2)
        saved = db.execute("""
            SELECT readings, retrieved_at FROM raw.weather_current
            WHERE location_id = 'paris' AND valid_at = %s
        """, (stamp,)).fetchone()
        assert saved[0] == revised[2] and saved[1] > before_revision
        verify(db, ["--city", "paris"], fixture, [revised], 0,
               ("success", 1, 0, 0, 1, 1, 0), "weather_current", 2)
        assert store_sample(db, "paris", *sample, retrieved_at=datetime(2026, 1, 1, tzinfo=UTC)) == (0, 0)
        assert db.execute("""
            SELECT readings, retrieved_at FROM raw.weather_current
            WHERE location_id = 'paris' AND valid_at = %s
        """, (stamp,)).fetchone() == saved
        print("Current revision verified: updated both temperatures once, retained one row and rejected an older write.")
        verify(db, test_args, fixture, [("2026-01-01T11:00:00+00:00", *sample[1:]), ValueError("fixture")], 1,
               ("partial", 1, 1, 0, 0, 1, 1), "weather_current", 3)
        verify(db, test_args, fixture, [QuotaExceeded("fixture")], 3,
               ("quota_exceeded", 0, 0, 0, 0, 0, 1), "weather_current", 3)
        args = ["--city", "paris", "--air-quality"]
        air = "ingestion.weather.postgres.fetch_air_quality"
        instant = datetime.fromisoformat(stamp)
        verify(db, args, air, [[(instant, {"pm10": 3})]], 0,
               ("success", 1, 1, 0, 0, 1, 0), "air_quality", 1)
        verify(db, args, air, [[(instant, {"pm10": 4})]], 0,
               ("success", 1, 0, 1, 0, 1, 0), "air_quality", 1)
        previous_air_time = db.execute("SELECT retrieved_at FROM raw.air_quality").fetchone()[0]
        verify(db, args, air, [[(instant, {"pm10": 4})]], 0,
               ("success", 1, 0, 0, 1, 1, 0), "air_quality", 1)
        air_time, air_values = db.execute("SELECT retrieved_at, readings FROM raw.air_quality").fetchone()
        assert air_time > previous_air_time and air_values["pm10"] == 4
        print("Unchanged air values refreshed the retrieval date without incrementing the revision count.")
        points = ([(instant, {"temperature_2m": 4})], [(date(2026, 1, 1), {"rain": None})])
        verify(db, ["--city", "paris", "--forecast"], "ingestion.weather.postgres.fetch_forecast",
               [points], 0, ("success", 2, 2, 0, 0, 1, 0), "forecast_hourly", 1)
        assert db.execute("SELECT count(*) FROM raw.forecast_daily").fetchone()[0] == 1
        verify(db, ["--city", "paris", "--history", "--start", "2026-01-01", "--end", "2026-01-16"],
               "ingestion.weather.history.fetch_archive",
               [[(datetime(2026, 1, 1, tzinfo=UTC), {"temperature_2m": 4})], ValueError("fixture")],
               1, ("partial", 1, 1, 0, 0, 0, 1), "weather_history", 1)


        check_city_extension(db)
        check_provenance_after_outage(db)


if __name__ == "__main__":
    check()
