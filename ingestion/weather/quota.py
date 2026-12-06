"""Reserve hundredths of an equivalent Open-Meteo call before sending it."""

import os
from datetime import date, datetime
from urllib.parse import parse_qs

DEFAULT_LIMITS = (480, 4000, 8000, 240000)
LIMIT_KEYS = (
    "OPEN_METEO_BUDGET_MINUTE", "OPEN_METEO_BUDGET_HOUR",
    "OPEN_METEO_BUDGET_DAY", "OPEN_METEO_BUDGET_MONTH",
)
WINDOWS = ("minute", "hour", "day", "31 days")
WINDOW_MINUTES = (1, 60, 1440, 44640)


class QuotaExceeded(RuntimeError):
    """The local budget cannot accommodate another attempt."""

    def __init__(self, message: str, *, resume_at: datetime | None = None):
        super().__init__(message)
        self.resume_at = resume_at


def request_units(query):
    params = parse_qs(query)
    variables = sum(
        len(value.split(","))
        for key in ("current", "hourly", "daily", "minutely_15")
        for value in params.get(key, [])
    )
    if "forecast_hours" in params:
        days = (int(params["forecast_hours"][0]) + 23) // 24
    elif "forecast_days" in params:
        days = int(params["forecast_days"][0])
    else:
        first = date.fromisoformat(params["start_date"][0])
        last = date.fromisoformat(params["end_date"][0])
        days = (last - first).days + 1
    locations = len(params["latitude"][0].split(","))
    models = len(params.get("models", ["best_match"])[0].split(","))
    # Round up and multiply each dimension independently for a conservative estimate.
    return (max(10, variables) * max(14, days) * locations * models * 10 + 13) // 14


def configured_limits():
    limits = []
    for key, maximum in zip(LIMIT_KEYS, DEFAULT_LIMITS, strict=True):
        raw = os.environ.get(key, str(maximum))
        try:
            value = int(raw)
        except ValueError as exc:
            raise ValueError(f"{key} must be an integer") from exc
        if not 1 <= value <= maximum:
            raise ValueError(f"{key} must be between 1 and {maximum}")
        limits.append(value * 100)
    return tuple(limits)


class DatabaseBudget:
    def __init__(self, database, limits):
        self.database = database
        self.limits = limits

    def reserve(self, query):
        units = request_units(query)
        with self.database.transaction(), self.database.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(1162692945, 1)")
            cursor.execute("SELECT date_trunc('minute', clock_timestamp())")
            minute = cursor.fetchone()[0]
            cursor.execute("""
                SELECT
                    coalesce(sum(units) FILTER (WHERE minute >= %s - interval '1 minute'), 0),
                    coalesce(sum(units) FILTER (WHERE minute >= %s - interval '1 hour'), 0),
                    coalesce(sum(units) FILTER (WHERE minute >= %s - interval '24 hours'), 0),
                    coalesce(sum(units), 0)
                FROM raw.open_meteo_usage
                WHERE minute >= %s - interval '744 hours'
            """, (minute, minute, minute, minute))
            blocked = []
            for name, length, used, limit in zip(
                WINDOWS, WINDOW_MINUTES, cursor.fetchone(), self.limits, strict=True
            ):
                if units > limit:
                    raise QuotaExceeded(f"Open-Meteo request exceeds configured {name} budget")
                excess = used + units - limit
                if excess <= 0:
                    continue
                # A bucket at the inclusive lower edge expires at the next minute.
                cursor.execute("""
                    SELECT minute + make_interval(mins => %s)
                    FROM (
                        SELECT minute, sum(units) OVER (ORDER BY minute) AS released
                        FROM raw.open_meteo_usage
                        WHERE minute >= %s - make_interval(mins => %s)
                    ) releases
                    WHERE released >= %s ORDER BY minute LIMIT 1
                """, (length + 1, minute, length, excess))
                blocked.append((cursor.fetchone()[0], name))
            if blocked:
                resume_at, window = max(blocked)
                raise QuotaExceeded(
                    f"Open-Meteo local budget exhausted for {window}, retry at {resume_at.isoformat()}",
                    resume_at=resume_at,
                )
            cursor.execute("""
                INSERT INTO raw.open_meteo_usage (minute, units, attempts) VALUES (%s, %s, 1)
                ON CONFLICT (minute) DO UPDATE SET
                    units = raw.open_meteo_usage.units + EXCLUDED.units,
                    attempts = raw.open_meteo_usage.attempts + 1
            """, (minute, units))
