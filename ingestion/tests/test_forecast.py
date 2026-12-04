import unittest
from datetime import UTC, date, datetime, timedelta

from ingestion.weather.forecast import parse_series


class ForecastTests(unittest.TestCase):
    def test_sunrise_uses_local_offset_for_each_date(self):
        payload = {
            "daily": {
                "time": ["2026-03-28", "2026-03-29"],
                "sunrise": [int(datetime(2026, 3, day, 6, 30, tzinfo=UTC).timestamp()) for day in (28, 29)],
            },
            "daily_units": {"sunrise": "unixtime"},
        }
        rows = parse_series(
            payload, "daily", {"sunrise": "unixtime"}, date.fromisoformat,
            timedelta(days=1), 2,
        )
        self.assertEqual(rows[0][1]["sunrise"], "2026-03-28T06:30:00+00:00")
        self.assertEqual(rows[1][1]["sunrise"], "2026-03-29T06:30:00+00:00")

    def test_rejects_misaligned_values(self):
        payload = {
            "daily": {"time": ["2026-03-28"], "precipitation_sum": []},
            "daily_units": {"precipitation_sum": "mm"},
        }
        with self.assertRaisesRegex(ValueError, "Mismatched"):
            parse_series(
                payload, "daily", {"precipitation_sum": "mm"}, date.fromisoformat,
                timedelta(days=1), 1,
            )
