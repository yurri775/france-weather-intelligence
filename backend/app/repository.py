"""Read the PostgreSQL data stored by the weather pipelines."""

from datetime import date, datetime
from typing import Any, Literal

import psycopg
from psycopg.rows import dict_row

from .schemas.analytics import Extreme, FreshnessFilters, Scope
from .schemas.weather import PageFilters

AIR_DOMAIN = "cams_europe"
AIR_SOURCE = "https://air-quality-api.open-meteo.com/v1/air-quality"
HISTORY_SOURCE = "https://archive-api.open-meteo.com/v1/archive"
CITY_FIELDS = "l.location_id, l.city, l.region, l.timezone"
CURRENT_FIELDS = "w.valid_at, w.retrieved_at, w.source, w.interval_seconds, w.readings"
LATEST_CURRENT = """
    LEFT JOIN LATERAL (
        SELECT valid_at, retrieved_at, source, interval_seconds, readings
        FROM raw.weather_current
        WHERE location_id = l.location_id AND valid_at <= now()
        ORDER BY valid_at DESC, retrieved_at DESC, source
        LIMIT 1
    ) w ON true
"""


def query(statement: str, parameters: tuple[Any, ...] | dict[str, Any] = ()) -> list[dict[str, Any]]:
    with psycopg.connect(row_factory=dict_row) as connection:
        connection.read_only = True
        return connection.execute(statement, parameters).fetchall()


def check_health():
    query("SELECT 1 FROM raw.dim_location LIMIT 1")


def check_readiness():
    # Resolve each relation and check reader permissions without scanning datasets.
    query("""
        SELECT (SELECT 1 FROM raw.dim_location LIMIT 0),
               (SELECT 1 FROM raw.weather_current LIMIT 0),
               (SELECT 1 FROM raw.weather_history LIMIT 0),
               (SELECT 1 FROM raw.forecast_snapshot LIMIT 0),
               (SELECT 1 FROM raw.forecast_hourly LIMIT 0),
               (SELECT 1 FROM raw.forecast_daily LIMIT 0),
               (SELECT 1 FROM raw.air_quality LIMIT 0),
               (SELECT 1 FROM analytics.mart_regional_weather LIMIT 0),
               (SELECT 1 FROM analytics.mart_current_weather LIMIT 0),
               (SELECT 1 FROM analytics.mart_city_comparison LIMIT 0),
               (SELECT 1 FROM analytics.mart_weather_extremes LIMIT 0),
               (SELECT 1 FROM analytics.mart_pipeline_health LIMIT 0),
               (SELECT 1 FROM analytics.mart_data_freshness LIMIT 0)
    """)


def find_city(city_id: str):
    rows = query(f"""
        SELECT {CITY_FIELDS}, l.latitude, l.longitude
        FROM raw.dim_location l WHERE l.active AND l.location_id = %s
    """, (city_id,))
    return rows[0] if rows else None


def current_weather(city_id: str | None = None):
    statement = f"""
        SELECT {CITY_FIELDS}, {CURRENT_FIELDS}
        FROM raw.dim_location l {LATEST_CURRENT}
        WHERE l.active
    """
    if city_id is not None:
        return query(statement + " AND l.location_id = %s", (city_id,))
    return query(statement + " ORDER BY l.location_id")


def city_page(
    filters: PageFilters,
    dataset: Literal["cities", "current", "air"] = "cities",
    air_hour: datetime | None = None,
):
    fields = f"{CITY_FIELDS}, l.latitude, l.longitude"
    join = ""
    if dataset == "current":
        fields = f"{CITY_FIELDS}, {CURRENT_FIELDS}"
        join = LATEST_CURRENT
    elif dataset == "air":
        fields = f"{CITY_FIELDS}, a.valid_at, a.retrieved_at, a.readings"
        join = """
            LEFT JOIN raw.air_quality a ON a.location_id = l.location_id
                AND a.source = %(air_source)s AND a.domain = %(air_domain)s
                AND a.valid_at = %(air_hour)s
        """
    rows = query(f"""
        WITH matching AS (
            SELECT location_id, city, region, timezone, latitude, longitude
            FROM raw.dim_location
            WHERE active
              AND (%(region)s::text IS NULL OR lower(region) = lower(%(region)s))
              AND (%(q)s::text IS NULL
                   OR strpos(lower(city), lower(%(q)s)) > 0
                   OR strpos(lower(location_id), lower(%(q)s)) > 0)
        ), page AS (
            SELECT * FROM matching ORDER BY location_id LIMIT %(limit)s OFFSET %(offset)s
        )
        SELECT counts.total, {fields}
        FROM (SELECT count(*) AS total FROM matching) counts
        LEFT JOIN page l ON true
        {join}
        ORDER BY l.location_id
    """, {
        **filters.model_dump(),
        "air_source": AIR_SOURCE,
        "air_domain": AIR_DOMAIN,
        "air_hour": air_hour,
    })
    total = rows[0]["total"]
    items = [row for row in rows if row["location_id"] is not None]
    for row in items:
        del row["total"]
    return {"items": items, "total": total, "limit": filters.limit, "offset": filters.offset}


def forecast(city_id: str):
    # A single read-only snapshot keeps both forecast grains coherent.
    with psycopg.connect(row_factory=dict_row) as connection:
        connection.read_only = True
        connection.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
        snapshot = connection.execute("""
            SELECT snapshot_id, source, retrieved_at FROM raw.forecast_snapshot
            WHERE location_id = %s ORDER BY snapshot_id DESC LIMIT 1
        """, (city_id,)).fetchone()
        if snapshot is None:
            return None
        key = (snapshot["snapshot_id"],)
        hourly = connection.execute("""
            SELECT valid_at, readings FROM raw.forecast_hourly
            WHERE snapshot_id = %s ORDER BY valid_at
        """, key).fetchall()
        daily = connection.execute("""
            SELECT local_date, timezone, readings FROM raw.forecast_daily
            WHERE snapshot_id = %s ORDER BY local_date
        """, key).fetchall()
    return {"source": snapshot["source"], "retrieved_at": snapshot["retrieved_at"], "hourly": hourly, "daily": daily}


def history(city_id: str, lower: datetime, upper: datetime):
    return query("""
        SELECT valid_at, readings, source, model, retrieved_at
        FROM raw.weather_history
        WHERE location_id = %s AND source = %s
          AND model = 'era5' AND valid_at >= %s AND valid_at < %s
        ORDER BY valid_at
    """, (city_id, HISTORY_SOURCE, lower, upper))


def air_quality(city_id: str, lower: datetime, upper: datetime):
    return query("""
        SELECT valid_at, retrieved_at, readings FROM raw.air_quality
        WHERE location_id = %s AND source = %s AND domain = %s
          AND valid_at >= %s AND valid_at < %s
        ORDER BY valid_at
    """, (city_id, AIR_SOURCE, AIR_DOMAIN, lower, upper))


def compare_cities(city_ids: list[str], start: date | None, end: date | None):
    return query("""
        SELECT c.location_id, c.city, c.region, c.timezone, c.valid_at, c.retrieved_at,
               c.source, c.temperature_c, coalesce(days.daily, '[]'::jsonb) AS daily
        FROM analytics.mart_current_weather c
        LEFT JOIN LATERAL (
            SELECT jsonb_agg(d ORDER BY d.local_date) AS daily
            FROM analytics.mart_city_comparison d
            WHERE d.location_id = c.location_id AND d.local_date BETWEEN %(start)s AND %(end)s
        ) days ON true
        WHERE c.location_id = ANY(%(city_ids)s::text[])
        ORDER BY array_position(%(city_ids)s::text[], c.location_id)
    """, {"city_ids": city_ids, "start": start, "end": end})


def latest_archive_day() -> date | None:
    return query("SELECT max(local_date) AS latest_day FROM analytics.mart_regional_weather")[0]["latest_day"]


def national_weather(start: date, end: date):
    return query("""
        SELECT local_date, sum(cities_available) AS cities_available,
               sum(mean_temperature_c * cities_available) / sum(cities_available) AS mean_temperature_c,
               min(min_temperature_c) AS min_temperature_c,
               max(max_temperature_c) AS max_temperature_c
        FROM analytics.mart_regional_weather
        WHERE local_date BETWEEN %s AND %s GROUP BY local_date ORDER BY local_date
    """, (start, end))


def regional_weather(start: date, end: date, region: str | None):
    return query("""
        SELECT region, local_date, cities_available, mean_temperature_c,
               min_temperature_c, max_temperature_c
        FROM analytics.mart_regional_weather
        WHERE local_date BETWEEN %(start)s AND %(end)s
          AND (%(region)s::text IS NULL OR lower(region) = lower(%(region)s))
        ORDER BY local_date, region
    """, {"start": start, "end": end, "region": region})


def weather_extremes(
    start: date, end: date, scope: Scope, region: str | None, extreme: Extreme | None,
):
    return query("""
        SELECT local_date, scope, region, extreme, location_id, city, temperature_c
        FROM analytics.mart_weather_extremes
        WHERE local_date BETWEEN %(start)s AND %(end)s AND scope = %(scope)s
          AND (%(region)s::text IS NULL OR lower(region) = lower(%(region)s))
          AND (%(extreme)s::text IS NULL OR extreme = %(extreme)s)
        ORDER BY local_date, region, extreme, location_id
    """, {"start": start, "end": end, "scope": scope, "region": region, "extreme": extreme})


def pipeline_runs():
    return query("SELECT * FROM analytics.mart_pipeline_health ORDER BY pipeline_name")


def data_freshness(filters: FreshnessFilters):
    result = query("""
        WITH matching AS (
            SELECT location_id, city, region, dataset, data_at, max_age_minutes, age_minutes, status
            FROM analytics.mart_data_freshness
            WHERE (%(city_id)s::text IS NULL OR location_id = %(city_id)s)
              AND (%(dataset)s::text IS NULL OR dataset = %(dataset)s)
              AND (%(status)s::text IS NULL OR status = %(status)s)
        ), page AS (
            SELECT * FROM matching ORDER BY location_id, dataset LIMIT %(limit)s OFFSET %(offset)s
        )
        SELECT (%(city_id)s::text IS NULL OR EXISTS (
                   SELECT 1 FROM raw.dim_location WHERE active AND location_id = %(city_id)s
               )) AS city_exists,
               (SELECT count(*) FROM matching) AS total,
               (SELECT jsonb_build_object(
                    'fresh', count(*) FILTER (WHERE status = 'fresh'),
                    'stale', count(*) FILTER (WHERE status = 'stale'),
                    'future', count(*) FILTER (WHERE status = 'future'),
                    'missing', count(*) FILTER (WHERE status = 'missing')
                ) FROM matching) AS counts,
               coalesce((SELECT jsonb_agg(p ORDER BY p.location_id, p.dataset) FROM page p), '[]'::jsonb) AS items
    """, filters.model_dump())[0]
    return {**result, "limit": filters.limit, "offset": filters.offset}
