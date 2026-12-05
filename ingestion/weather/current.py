"""Fetch current Open-Meteo data and retain distinct samples locally."""

import argparse
import http.client
import json
import logging
import math
import random
import re
import sqlite3
import time
from contextlib import closing
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import TypeGuard
from urllib.parse import urlencode
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

HOST = "api.open-meteo.com"
SOURCE = f"https://{HOST}/v1/forecast"
CONFIG = Path(__file__).resolve().parents[1] / "config/cities.json"
UNITS = {
    "temperature_2m": "°C",
    "apparent_temperature": "°C",
    "relative_humidity_2m": "%",
    "precipitation": "mm",
    "rain": "mm",
    "snowfall": "cm",
    "weather_code": "wmo code",
    "cloud_cover": "%",
    "surface_pressure": "hPa",
    "wind_speed_10m": "km/h",
    "wind_direction_10m": "°",
    "wind_gusts_10m": "km/h",
}
LOG = logging.getLogger(__name__)


def number(value: object) -> TypeGuard[int | float]:
    return type(value) is int or (type(value) is float and math.isfinite(value))


def load_cities(path):
    cities = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(cities, list) or not cities:
        raise ValueError("Expected a nonempty city list")
    ids = set()
    for city in cities:
        if not isinstance(city, dict):
            raise ValueError("Invalid city object")
        slug = city.get("id")
        if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
            raise ValueError("Invalid city ID")
        if slug in ids:
            raise ValueError(f"Duplicate city ID: {slug}")
        ids.add(slug)
        for key in ("city", "region", "timezone"):
            if not isinstance(city.get(key), str) or not city[key].strip():
                raise ValueError(f"{slug}: invalid {key}")
        for key, limit in (("latitude", 90), ("longitude", 180)):
            value = city.get(key)
            if not number(value) or abs(value) > limit:
                raise ValueError(f"{slug}: invalid {key}")
        ZoneInfo(city["timezone"])
    return cities


def validate(payload):
    if not isinstance(payload, dict) or payload.get("utc_offset_seconds") != 0:
        raise ValueError("Expected a UTC response")
    current = payload.get("current")
    units = payload.get("current_units")
    if not isinstance(current, dict) or not isinstance(units, dict):
        raise ValueError("Missing current conditions")
    timestamp = current.get("time")
    interval = current.get("interval")
    if type(timestamp) is not int or type(interval) is not int or interval <= 0:
        raise ValueError("Invalid timestamp or interval")
    try:
        valid_at = datetime.fromtimestamp(timestamp, UTC).isoformat()
    except (ValueError, OverflowError, OSError) as exc:
        raise ValueError("Invalid timestamp") from exc
    readings = {}
    for key, unit in UNITS.items():
        value = current.get(key)
        if key in current and units.get(key) != unit:
            raise ValueError(f"Unexpected unit for {key}")
        if value is not None and not number(value):
            raise ValueError(f"Invalid value for {key}")
        readings[key] = value
    if all(value is None for value in readings.values()):
        raise ValueError("No current readings available")
    return valid_at, interval, readings


def retry_delay(header, attempt):
    delay = 2 ** attempt + random.random()
    if not header:
        return delay
    try:
        requested = int(header)
    except ValueError:
        try:
            requested = (parsedate_to_datetime(header) - datetime.now(UTC)).total_seconds()
        except (TypeError, ValueError, OverflowError):
            return delay
    return max(delay, requested)


class OpenMeteo:
    def __init__(self, reserve=None, *, host=HOST, path="/v1/forecast"):
        self.reserve = reserve
        self.path = path
        self.source = f"https://{host}{path}"
        self.connection = http.client.HTTPSConnection(host, timeout=5)
        self.blocked_until = 0

    def close(self):
        self.connection.close()

    def current(self, city):
        query = urlencode({
            "latitude": city["latitude"],
            "longitude": city["longitude"],
            "current": ",".join(UNITS),
            "timezone": "GMT",
            "timeformat": "unixtime",
            "forecast_days": 1,
        })
        return validate(self.request(city, query))

    def request(self, city, query):
        for attempt in range(3):
            if time.monotonic() < self.blocked_until:
                raise RuntimeError("Open-Meteo cooling down")
            if self.reserve is not None:
                self.reserve(query)
            started = time.monotonic()
            header = None
            try:
                self.connection.request("GET", f"{self.path}?{query}")
                response = self.connection.getresponse()
                body = response.read(65537)
                if len(body) > 65536:
                    self.close()
                    raise ValueError("Response exceeds size limit")
                LOG.info(
                    "city=%s source=%s attempt=%s status=%s latency_ms=%.0f",
                    city["id"], self.source, attempt + 1, response.status,
                    (time.monotonic() - started) * 1000,
                )
                if response.status == 200:
                    return json.loads(body)
                if response.status != 429 and not 500 <= response.status <= 599:
                    raise RuntimeError(f"HTTP {response.status}")
                reason = f"HTTP {response.status}"
                header = response.getheader("Retry-After")
            except (OSError, http.client.HTTPException) as exc:
                self.close()
                reason = type(exc).__name__

            delay = retry_delay(header, attempt)
            if reason == "HTTP 429" or header:
                self.blocked_until = time.monotonic() + delay
            will_retry = attempt < 2 and delay <= 15
            LOG.warning(
                "city=%s source=%s attempt=%s error=%s retry=%s delay_s=%.2f",
                city["id"], self.source, attempt + 1, reason, will_retry, delay,
            )
            if not will_retry:
                raise RuntimeError(reason)
            time.sleep(max(delay, self.blocked_until - time.monotonic()))
        raise AssertionError("Retry loop exhausted")


def collect(cities, database, client):
    database.execute("""
        CREATE TABLE IF NOT EXISTS weather_current (
            city_id TEXT NOT NULL,
            valid_at TEXT NOT NULL,
            source TEXT NOT NULL,
            interval_seconds INTEGER NOT NULL,
            retrieved_at TEXT NOT NULL,
            readings TEXT NOT NULL,
            PRIMARY KEY (city_id, valid_at, source)
        )
    """)
    errors = 0
    written = 0
    for city in cities:
        try:
            timestamp, interval, readings = client.current(city)
        except (RuntimeError, ValueError) as exc:
            LOG.error("city=%s error=%s", city["id"], exc)
            errors += 1
            continue
        with database:
            cursor = database.execute("""
                INSERT INTO weather_current VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(city_id, valid_at, source) DO UPDATE SET
                    interval_seconds = excluded.interval_seconds,
                    retrieved_at = excluded.retrieved_at,
                    readings = excluded.readings
                WHERE weather_current.retrieved_at < excluded.retrieved_at
                  AND (weather_current.interval_seconds IS NOT excluded.interval_seconds
                       OR weather_current.readings IS NOT excluded.readings)
            """, (
                city["id"], timestamp, SOURCE, interval,
                datetime.now(UTC).isoformat(), json.dumps(readings, allow_nan=False),
            ))
            written += cursor.rowcount
    LOG.info("cities=%s written=%s failed=%s", len(cities), written, errors)
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument("--database", type=Path, default=Path("data/weather.sqlite3"))
    parser.add_argument("--city", action="append", help="Collect only the selected city ID")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        cities = load_cities(args.config)
        if args.city:
            unknown = set(args.city) - {city["id"] for city in cities}
            if unknown:
                parser.error(f"Unknown cities: {', '.join(sorted(unknown))}")
            cities = [city for city in cities if city["id"] in args.city]
        args.database.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(args.database)) as database, closing(OpenMeteo()) as client:
            return int(collect(cities, database, client) > 0)
    except (ValueError, OSError, ZoneInfoNotFoundError, sqlite3.Error) as exc:
        LOG.error("%s", exc)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
