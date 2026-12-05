import json
import sqlite3
import unittest
from contextlib import closing
from unittest.mock import Mock, patch

from ingestion.weather.current import CONFIG, OpenMeteo, collect, load_cities, validate


def sample():
    return {
        "utc_offset_seconds": 0,
        "current": {"time": 1700000000, "interval": 900, "temperature_2m": 10},
        "current_units": {"temperature_2m": "°C"},
    }


class CurrentTests(unittest.TestCase):
    def test_geographic_coverage(self):
        cities = load_cities(CONFIG)
        self.assertEqual(len(cities), 20)
        self.assertEqual(len({city["region"] for city in cities}), 13)

    def test_validation_preserves_missing_readings(self):
        timestamp, interval, values = validate(sample())
        self.assertTrue(timestamp.endswith("+00:00"))
        self.assertEqual(interval, 900)
        self.assertIsNone(values["rain"])

    def test_rejects_unexpected_unit(self):
        payload = sample()
        payload["current_units"]["temperature_2m"] = "°F"
        with self.assertRaisesRegex(ValueError, "unit"):
            validate(payload)

    def test_partial_failure_and_idempotence(self):
        cities = load_cities(CONFIG)[:2]
        client = Mock()
        result = validate(sample())
        client.current.side_effect = [RuntimeError("test outage"), result, result, result]
        with closing(sqlite3.connect(":memory:")) as database:
            with self.assertLogs(level="ERROR"):
                self.assertEqual(collect(cities, database, client), 1)
            self.assertEqual(collect(cities, database, client), 0)
            rows = database.execute("SELECT COUNT(*) FROM weather_current").fetchone()
            self.assertEqual(rows, (2,))

    def test_revision_replaces_same_current_sample(self):
        cities = load_cities(CONFIG)[:1]
        client = Mock()
        stamp, interval, first = validate(sample())
        revised = {**first, "temperature_2m": 10.4, "apparent_temperature": 7.8}
        client.current.side_effect = [(stamp, interval, first), (stamp, interval, revised), (stamp, interval, revised)]
        with closing(sqlite3.connect(":memory:")) as database:
            self.assertEqual(collect(cities, database, client), 0)
            self.assertEqual(collect(cities, database, client), 0)
            rows = database.execute("SELECT readings, retrieved_at FROM weather_current").fetchall()
            self.assertEqual(len(rows), 1)
            self.assertEqual(json.loads(rows[0][0]), revised)
            self.assertEqual(collect(cities, database, client), 0)
            self.assertEqual(database.execute("SELECT readings, retrieved_at FROM weather_current").fetchall(), rows)

    @patch("ingestion.weather.current.http.client.HTTPSConnection")
    def test_long_retry_after_skips_further_calls(self, connection):
        response = connection.return_value.getresponse.return_value
        response.read.return_value = b"{}"
        response.status = 429
        response.getheader.return_value = "120"
        client = OpenMeteo()
        city = load_cities(CONFIG)[0]
        with self.assertRaisesRegex(RuntimeError, "429"):
            client.current(city)
        with self.assertRaisesRegex(RuntimeError, "cooling down"):
            client.current(city)
        connection.return_value.request.assert_called_once()
