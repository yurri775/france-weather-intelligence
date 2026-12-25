"""Drive a disposable collector through a valid response and transport failures."""

import json
import sys
from datetime import UTC, datetime
from unittest.mock import patch

import psycopg

from ingestion.weather.current import UNITS
from ingestion.weather.postgres import main


def check(phase: str) -> None:
    assert phase in ("fresh", "stale", "recovered")
    with psycopg.connect(autocommit=True) as db:
        assert db.info.dbname.startswith("weather_outage_test_")
        query = """
            SELECT valid_at, retrieved_at, source, interval_seconds, readings
            FROM raw.weather_current WHERE location_id = 'paris'
        """
        before = db.execute(query).fetchall()
        with (
            patch("ingestion.weather.current.http.client.HTTPSConnection") as connector,
            patch("ingestion.weather.current.time.sleep"),
        ):
            transport = connector.return_value
            if phase in ("fresh", "recovered"):
                assert not before if phase == "fresh" else len(before) == 1
                timestamp = int(datetime.now(UTC).timestamp()) // 900 * 900
                temperature, apparent = (7.8, 4.5) if phase == "fresh" else (9.2, 5.8)
                transport.getresponse.return_value.status = 200
                transport.getresponse.return_value.read.return_value = json.dumps({
                    "utc_offset_seconds": 0,
                    "current_units": UNITS,
                    "current": {
                        "time": timestamp, "interval": 900,
                        "temperature_2m": temperature, "apparent_temperature": apparent,
                    },
                }).encode()
                assert main(["--city", "paris"]) == 0
                transport.getresponse.assert_called_once()
                rows = db.execute(query).fetchall()
                if phase == "fresh":
                    assert len(rows) == 1
                else:
                    assert len(rows) == 2
                    assert sum(row[4]["temperature_2m"] == 7.8 for row in rows) == 1
                    assert sum(row[4]["temperature_2m"] == 9.2 for row in rows) == 1
            else:
                assert len(before) == 1
                transport.getresponse.side_effect = TimeoutError("simulated upstream outage")
                assert main(["--city", "paris"]) == 1
                assert transport.getresponse.call_count == 3
                assert db.execute(query).fetchall() == before

        run = db.execute("""
            SELECT status, records_received, records_inserted, cities_succeeded, error_count
            FROM raw.ingestion_runs ORDER BY started_at DESC LIMIT 1
        """).fetchone()
        assert run == (("success", 1, 1, 1, 0) if phase in ("fresh", "recovered")
                       else ("failed", 0, 0, 0, 1)), run
        print(f"Collector {phase}: {run}", flush=True)


if __name__ == "__main__":
    check(sys.argv[1])
