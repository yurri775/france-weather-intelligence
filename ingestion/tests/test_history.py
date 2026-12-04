import unittest
from datetime import date
from urllib.parse import urlencode

from ingestion.weather.history import HISTORY_UNITS, history_dates, windows
from ingestion.weather.quota import request_units


class HistoryTests(unittest.TestCase):
    def test_default_covers_30_complete_days_with_publication_margin(self):
        start, end = history_dates(today=date(2026, 12, 3))
        self.assertEqual((start, end), (date(2026, 10, 28), date(2026, 11, 26)))
        parts = list(windows(start, end))
        self.assertEqual([(last - first).days + 1 for first, last in parts], [14, 14, 2])

    def test_rejects_dates_beyond_available_history(self):
        with self.assertRaisesRegex(ValueError, "History dates"):
            history_dates(end=date(2026, 12, 1), today=date(2026, 12, 3))

    def test_archive_quota_uses_inclusive_dates(self):
        query = urlencode({
            "latitude": 48.8566, "models": "era5",
            "start_date": "2026-11-01", "end_date": "2026-11-14",
            "hourly": ",".join(HISTORY_UNITS),
        })
        self.assertEqual(request_units(query), 110)
