import unittest
from datetime import datetime, timedelta
from unittest.mock import Mock
from urllib.parse import parse_qs

from ingestion.weather.air_quality import fetch_air_quality
from ingestion.weather.quota import request_units


class AirQualityTests(unittest.TestCase):
    def test_requests_cams_europe_and_preserves_nulls(self):
        client = Mock()
        midnight = datetime(2026, 12, 3)
        client.request.return_value = {
            "utc_offset_seconds": 0,
            "hourly": {
                "time": [(midnight + timedelta(hours=i)).isoformat() for i in range(72)],
                "pm10": [None] + [10] * 71,
            },
            "hourly_units": {"pm10": "μg/m³"},
        }
        rows = fetch_air_quality(client, {"latitude": 48.8566, "longitude": 2.3522})
        self.assertEqual(len(rows), 72)
        self.assertIsNone(rows[0][1]["pm10"])
        self.assertEqual(rows[1][1]["pm10"], 10)
        query = client.request.call_args.args[1]
        self.assertEqual(parse_qs(query)["domains"], ["cams_europe"])
        self.assertEqual(request_units(query), 100)

    def test_rejects_non_utc_data(self):
        client = Mock()
        client.request.return_value = {"utc_offset_seconds": 3600}
        with self.assertRaisesRegex(ValueError, "UTC"):
            fetch_air_quality(client, {"latitude": 48.8566, "longitude": 2.3522})
