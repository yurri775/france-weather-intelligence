import json
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from unittest.mock import Mock, patch

import pytest

from ingestion.weather.current import OpenMeteo, retry_delay

CITY = {"id": "paris"}


def response(status, retry_after=None):
    return Mock(status=status, **{
        "read.return_value": json.dumps({"ok": True}).encode(),
        "getheader.return_value": retry_after,
    })


@pytest.mark.parametrize("failure", [TimeoutError("fixture"), response(429, "3")])
def test_retry_reserves_again_and_logs_source(failure, caplog):
    reserve = Mock()
    clock = [10.0]

    def sleep(seconds):
        clock[0] += seconds

    with (
        patch("ingestion.weather.current.http.client.HTTPSConnection") as connector,
        patch("ingestion.weather.current.time.monotonic", side_effect=lambda: clock[0]),
        patch("ingestion.weather.current.time.sleep", side_effect=sleep) as wait,
    ):
        client = OpenMeteo(reserve, host="archive-api.open-meteo.com", path="/v1/archive")
        connector.return_value.getresponse.side_effect = [failure, response(200)]
        assert client.request(CITY, "fixture=1") == {"ok": True}
    assert [call.args for call in reserve.call_args_list] == [("fixture=1",)] * 2
    assert "source=https://archive-api.open-meteo.com/v1/archive" in caplog.text
    if isinstance(failure, TimeoutError):
        connector.return_value.close.assert_called_once()
        assert "error=TimeoutError" in caplog.text
    else:
        wait.assert_called_once_with(3)
        assert "error=HTTP 429" in caplog.text


def test_http_date_retry_after():
    now = datetime(2026, 12, 4, tzinfo=UTC)
    with patch("ingestion.weather.current.datetime") as clock:
        clock.now.return_value = now
        assert retry_delay(format_datetime(now + timedelta(seconds=8), usegmt=True), 0) == 8
        assert 1 <= retry_delay(format_datetime(now - timedelta(seconds=8), usegmt=True), 0) < 2
