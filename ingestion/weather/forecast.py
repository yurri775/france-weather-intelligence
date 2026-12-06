"""Fetch and store versioned hourly and daily forecasts."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

from ingestion.weather.current import SOURCE, UNITS, number

HOURLY = {
    **{key: UNITS[key] for key in (
        "temperature_2m", "precipitation", "weather_code", "wind_speed_10m", "wind_gusts_10m",
    )},
    "precipitation_probability": "%",
    "uv_index": "",
}
DAILY = {
    "temperature_2m_min": "°C",
    "temperature_2m_max": "°C",
    "precipitation_sum": "mm",
    "precipitation_probability_max": "%",
    "weather_code": "wmo code",
    "wind_speed_10m_max": "km/h",
    "wind_gusts_10m_max": "km/h",
    "uv_index_max": "",
    "sunrise": "unixtime",
    "sunset": "unixtime",
}


def utc_hour(value):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() not in (None, timedelta(0)) or stamp.minute or stamp.second or stamp.microsecond:
        raise ValueError("Expected a whole UTC hour")
    return stamp.replace(tzinfo=UTC)


def unix_time(value):
    if type(value) is not int:
        raise ValueError("Expected integer Unix time")
    return datetime.fromtimestamp(value, UTC)


def parse_series(payload, name, units, parse_time, interval, length):
    if not isinstance(payload, dict):
        raise ValueError(f"Invalid {name} response")
    series = payload.get(name)
    reported_units = payload.get(f"{name}_units")
    if not isinstance(series, dict) or not isinstance(reported_units, dict):
        raise ValueError(f"Missing {name} data or units")
    times = series.get("time")
    if not isinstance(times, list) or len(times) != length:
        raise ValueError(f"Unexpected {name} horizon")
    try:
        parsed = [parse_time(value) for value in times]
    except (TypeError, ValueError, OverflowError, OSError) as exc:
        raise ValueError(f"Invalid {name} timestamp") from exc
    if any(right - left != interval for left, right in zip(parsed, parsed[1:])):
        raise ValueError(f"Unexpected {name} timestamp spacing")

    rows: list[dict[str, int | float | str | None]] = [{} for _ in parsed]
    for key, unit in units.items():
        values = series.get(key, [None] * length)
        if key in series and reported_units.get(key) != unit:
            raise ValueError(f"Unexpected {name} unit for {key}")
        if not isinstance(values, list) or len(values) != length:
            raise ValueError(f"Mismatched {name} series for {key}")
        for row, value in zip(rows, values, strict=True):
            if value is not None:
                if key in {"sunrise", "sunset"}:
                    try:
                        value = unix_time(value).isoformat()
                    except (ValueError, OverflowError, OSError) as exc:
                        raise ValueError(f"Invalid {name} value for {key}") from exc
                elif not number(value):
                    raise ValueError(f"Invalid {name} value for {key}")
            row[key] = value
    if not any(value is not None for row in rows for value in row.values()):
        raise ValueError(f"No {name} values available")
    return list(zip(parsed, rows, strict=True))


def fetch_forecast(client, city):
    location = {
        "latitude": city["latitude"], "longitude": city["longitude"],
    }
    hourly = client.request(city, urlencode({
        **location, "timezone": "GMT", "forecast_hours": 168, "hourly": ",".join(HOURLY),
    }))
    if not isinstance(hourly, dict) or hourly.get("utc_offset_seconds") != 0:
        raise ValueError("Expected UTC hourly forecast")
    hours = parse_series(
        hourly, "hourly", HOURLY,
        utc_hour,
        timedelta(hours=1), 168,
    )
    daily = client.request(city, urlencode({
        **location, "timezone": city["timezone"], "forecast_days": 7,
        "timeformat": "unixtime", "daily": ",".join(DAILY),
    }))
    offset = daily.get("utc_offset_seconds") if isinstance(daily, dict) else None
    if type(offset) is not int or abs(offset) >= 86400:
        raise ValueError("Invalid daily UTC offset")
    days = parse_series(
        daily, "daily", DAILY,
        lambda value: (unix_time(value) + timedelta(seconds=offset)).date(),
        timedelta(days=1), 7,
    )
    return hours, days


def store_forecast(database, city, hours, days):
    from psycopg.types.json import Jsonb

    retrieved_at = datetime.now(UTC)
    data = [(stamp.isoformat(), values) for stamp, values in hours + days]
    serial = json.dumps([city["timezone"], data], sort_keys=True, allow_nan=False)
    fingerprint = hashlib.sha256(serial.encode()).hexdigest()
    with database.transaction(), database.cursor() as cursor:
        cursor.execute(
            "SELECT location_id FROM raw.dim_location WHERE location_id = %s FOR UPDATE",
            (city["id"],),
        )
        cursor.execute("""
            SELECT fingerprint FROM raw.forecast_snapshot
            WHERE location_id = %s AND source = %s ORDER BY snapshot_id DESC LIMIT 1
        """, (city["id"], SOURCE))
        if cursor.fetchone() == (fingerprint,):
            return 0
        cursor.execute("""
            INSERT INTO raw.forecast_snapshot (location_id, source, retrieved_at, fingerprint)
            VALUES (%s, %s, %s, %s) RETURNING snapshot_id
        """, (city["id"], SOURCE, retrieved_at, fingerprint))
        snapshot = cursor.fetchone()[0]
        cursor.executemany("""
            INSERT INTO raw.forecast_hourly (snapshot_id, valid_at, readings) VALUES (%s, %s, %s)
        """, [(snapshot, stamp, Jsonb(values)) for stamp, values in hours])
        cursor.executemany("""
            INSERT INTO raw.forecast_daily (snapshot_id, local_date, timezone, readings)
            VALUES (%s, %s, %s, %s)
        """, [(snapshot, stamp, city["timezone"], Jsonb(values)) for stamp, values in days])
    return len(hours) + len(days)
