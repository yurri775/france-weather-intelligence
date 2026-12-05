"""Read-only operational checks for the weather warehouse."""

import os
from datetime import UTC, datetime, timedelta

import psycopg


def reader_connection():
    return psycopg.connect(
        user="weather_reader",
        password=os.environ["WEATHER_READER_PASSWORD"],
        options="-c default_transaction_read_only=on -c statement_timeout=15000",
    )


def current_quality(database, max_age_minutes: int):
    rows = database.execute("""
        SELECT l.location_id, latest.valid_at
        FROM raw.dim_location l
        LEFT JOIN LATERAL (
            SELECT valid_at FROM raw.weather_current
            WHERE location_id = l.location_id
            ORDER BY valid_at DESC LIMIT 1
        ) latest ON true
        WHERE l.active ORDER BY l.location_id
    """).fetchall()
    duplicate = database.execute("""
        SELECT EXISTS (
            SELECT 1 FROM raw.weather_current
            GROUP BY location_id, valid_at, source HAVING count(*) > 1
        )
    """).fetchone()
    if duplicate is None:
        raise RuntimeError("Missing duplicate-check result")

    now = datetime.now(UTC)
    cutoff = now - timedelta(minutes=max_age_minutes)
    missing = [city for city, stamp in rows if stamp is None]
    stale = [city for city, stamp in rows if stamp is not None and stamp < cutoff]
    future = [city for city, stamp in rows if stamp is not None and stamp > now]
    return {
        "active_cities": len(rows),
        "missing": missing,
        "stale": stale,
        "future": future,
        "duplicate_samples": duplicate[0],
    }


def history_retention_preview(database, days: int):
    cutoff = datetime.now(UTC) - timedelta(days=days)
    row = database.execute(
        "SELECT count(*) FROM raw.weather_history WHERE valid_at < %s", (cutoff,),
    ).fetchone()
    if row is None:
        raise RuntimeError("Missing retention count")
    return {"days": days, "cutoff_utc": cutoff.isoformat(), "eligible_rows": row[0]}
