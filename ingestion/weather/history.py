"""Backfill hourly ERA5 reanalysis in resumable UTC windows."""

from datetime import UTC, date, datetime, time, timedelta
from urllib.parse import urlencode

from ingestion.weather.current import UNITS
from ingestion.weather.forecast import parse_series, utc_hour

ARCHIVE_HOST = "archive-api.open-meteo.com"
ARCHIVE_PATH = "/v1/archive"
SOURCE = f"https://{ARCHIVE_HOST}{ARCHIVE_PATH}"
MODEL = "era5"
EARLIEST = date(1940, 1, 1)
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)
HISTORY_UNITS = {key: value for key, value in UNITS.items() if key != "wind_gusts_10m"}


def history_dates(start=None, end=None, today=None):
    today = today or datetime.now(UTC).date()
    latest = today - 7 * DAY
    end = end or latest
    start = start or end - 29 * DAY
    if not EARLIEST <= start <= end <= latest:
        raise ValueError(f"History dates must be ordered and between {EARLIEST} and {latest}")
    return start, end


def scheduled_history_dates(
    start: str | None, end: str | None, run_date: date
) -> tuple[date, date]:
    if start is None and end is None:
        latest = run_date - 7 * DAY
        return history_dates(latest - 6 * DAY, latest, today=run_date)
    if start is None or end is None:
        raise ValueError("Provide both start and end dates")

    first, last = history_dates(date.fromisoformat(start), date.fromisoformat(end), today=run_date)
    if (last - first).days >= 31:
        raise ValueError("An Airflow history run is limited to 31 inclusive UTC days")
    return first, last


def windows(start, end):
    while start <= end:
        stop = min(start + 13 * DAY, end)
        yield start, stop
        start = stop + DAY


def utc_start(day):
    return datetime.combine(day, time.min, tzinfo=UTC)


def fetch_archive(client, city, start, end):
    response = client.request(city, urlencode({
        "latitude": city["latitude"], "longitude": city["longitude"],
        "start_date": start.isoformat(), "end_date": end.isoformat(),
        "models": MODEL, "timezone": "GMT", "hourly": ",".join(HISTORY_UNITS),
    }))
    if not isinstance(response, dict) or response.get("utc_offset_seconds") != 0:
        raise ValueError("Expected UTC history")
    rows = parse_series(
        response, "hourly", HISTORY_UNITS,
        utc_hour,
        HOUR, (end - start).days * 24 + 24,
    )
    if rows[0][0] != utc_start(start):
        raise ValueError("History begins outside the requested window")
    return rows


def backfill(database, client, city, start, end, *, run):
    from psycopg.types.json import Jsonb

    inserted = skipped = 0
    for first, last in windows(start, end):
        count = database.execute("""
            SELECT count(*) FROM raw.weather_history
            WHERE location_id = %s AND source = %s AND model = %s
              AND valid_at >= %s AND valid_at < %s
        """, (city["id"], SOURCE, MODEL, utc_start(first), utc_start(last + DAY))).fetchone()[0]
        if count == (last - first).days * 24 + 24:
            skipped += 1
            continue
        rows = fetch_archive(client, city, first, last)
        run.received(len(rows))
        retrieved_at = datetime.now(UTC)
        with database.transaction(), database.cursor() as cursor:
            cursor.executemany("""
                INSERT INTO raw.weather_history
                    (location_id, valid_at, retrieved_at, source, model, interval_seconds, readings)
                VALUES (%s, %s, %s, %s, %s, 3600, %s)
                ON CONFLICT (location_id, source, model, valid_at) DO NOTHING
            """, [
                (city["id"], stamp, retrieved_at, SOURCE, MODEL, Jsonb(readings))
                for stamp, readings in rows
            ])
            inserted += cursor.rowcount
            run.written(len(rows), cursor.rowcount)
    return inserted, skipped
