from datetime import UTC, date, datetime, timedelta
from unittest.mock import Mock
from urllib.parse import parse_qs

import pytest

from ingestion.weather import air_quality, forecast, history

CITY = {"id": "paris", "latitude": 48.8566, "longitude": 2.3522, "timezone": "Europe/Paris"}
FIRST = datetime(2026, 3, 28, tzinfo=UTC)


def hourly(size, key, unit):
    return {
        "utc_offset_seconds": 0,
        "hourly_units": {key: unit},
        "hourly": {
            "time": [(FIRST + timedelta(hours=index)).isoformat() for index in range(size)],
            key: [0, None] + [10] * (size - 2),
        },
    }


@pytest.mark.parametrize("mode, size, key, unit, expected", [
    (history, 24, "temperature_2m", "°C", {"models": ["era5"]}),
    (air_quality, 72, "pm10", "μg/m³", {"domains": ["cams_europe"]}),
])
def test_hourly_query_and_readings(mode, size, key, unit, expected):
    client = Mock()
    client.request.return_value = hourly(size, key, unit)
    fetch = mode.fetch_air_quality if mode is air_quality else mode.fetch_archive
    args = () if mode is air_quality else (FIRST.date(), FIRST.date())
    rows = fetch(client, CITY, *args)
    assert len(rows) == size
    assert rows[0][0] == FIRST
    assert rows[0][1][key] == 0 and rows[1][1][key] is None
    query = parse_qs(client.request.call_args.args[1])
    assert query["timezone"] == ["GMT"]
    assert all(query[k] == v for k, v in expected.items())
    units = mode.UNITS if mode is air_quality else mode.HISTORY_UNITS
    assert query["hourly"] == [",".join(units)]
    client.request.return_value["hourly_units"][key] = "incorrect"
    with pytest.raises(ValueError, match="Unexpected hourly unit"):
        fetch(client, CITY, *args)


def test_forecast_contract_uses_unix_solar_instants_and_local_dates():
    midnight = FIRST - timedelta(hours=1)
    daily = {
        "utc_offset_seconds": 3600,
        "daily": {
            "time": [int((midnight + timedelta(days=i)).timestamp()) for i in range(7)],
            "sunrise": [int((FIRST + timedelta(hours=6, minutes=30)).timestamp())] * 2 + [None] * 5,
        },
        "daily_units": {"sunrise": "unixtime"},
    }
    client = Mock()
    client.request.side_effect = [hourly(168, "temperature_2m", "°C"), daily]
    hours, days = forecast.fetch_forecast(client, CITY)
    assert len(hours) == 168 and hours[0][0] == FIRST
    assert hours[1][1]["temperature_2m"] is None
    assert [point[0] for point in days] == [date(2026, 3, 28) + timedelta(days=i) for i in range(7)]
    assert days[0][1]["sunrise"] == "2026-03-28T06:30:00+00:00"
    assert days[2][1]["sunrise"] is None
    first_query, second_query = [parse_qs(call.args[1]) for call in client.request.call_args_list]
    assert first_query["hourly"] == [",".join(forecast.HOURLY)]
    assert first_query["forecast_hours"] == ["168"]
    assert "forecast_days" not in first_query
    assert second_query["daily"] == [",".join(forecast.DAILY)]
    assert second_query["forecast_days"] == ["7"]
    assert second_query["timeformat"] == ["unixtime"]
    assert second_query["timezone"] == ["Europe/Paris"]


@pytest.mark.parametrize("stamp", ["2026-03-28T00:00:00+02:00", "2026-03-28T00:15:00"])
def test_hourly_rejects_non_utc_or_unaligned_time(stamp):
    payload = hourly(2, "temperature_2m", "°C")
    payload["hourly"]["time"][0] = stamp
    with pytest.raises(ValueError, match="Invalid hourly timestamp"):
        forecast.parse_series(
            payload, "hourly", {"temperature_2m": "°C"}, forecast.utc_hour, timedelta(hours=1), 2
        )
