import unittest
from unittest.mock import Mock, patch
from urllib.parse import urlencode

from ingestion.weather.current import CONFIG, UNITS, OpenMeteo, load_cities
from ingestion.weather.quota import QuotaExceeded, configured_limits, request_units


class QuotaTests(unittest.TestCase):
    def test_equivalent_call_estimate(self):
        params = {"latitude": "48.8", "forecast_days": 1, "current": ",".join(UNITS)}
        self.assertEqual(request_units(urlencode(params)), 120)
        params.update(forecast_days=28, latitude="48.8,43.3")
        self.assertEqual(request_units(urlencode(params)), 480)

    def test_equivalent_call_estimate_for_hourly_forecast(self):
        params = {"latitude": "48.8", "forecast_hours": 168, "hourly": "temperature_2m"}
        self.assertEqual(request_units(urlencode(params)), 100)
        params["forecast_hours"] = 337
        self.assertEqual(request_units(urlencode(params)), 108)

    @patch.dict("os.environ", {"OPEN_METEO_BUDGET_DAY": "8001"})
    def test_rejects_limits_above_local_maximum(self):
        with self.assertRaisesRegex(ValueError, "OPEN_METEO_BUDGET_DAY"):
            configured_limits()

    @patch("ingestion.weather.current.time.sleep")
    @patch("ingestion.weather.current.http.client.HTTPSConnection")
    def test_retry_reserves_before_sending(self, connection, sleep):
        response = connection.return_value.getresponse.return_value
        response.read.return_value = b"{}"
        response.status = 503
        response.getheader.return_value = None
        reserve = Mock(side_effect=[None, QuotaExceeded("budget exhausted")])
        client = OpenMeteo(reserve=reserve)
        with self.assertRaises(QuotaExceeded):
            client.current(load_cities(CONFIG)[0])
        self.assertEqual(reserve.call_count, 2)
        connection.return_value.request.assert_called_once()
        sleep.assert_called_once()
