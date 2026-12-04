"""Read the latest Open-Meteo sample for each city in the warehouse."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Literal

import psycopg
from fastapi import FastAPI, HTTPException, Path, Query, Response
from psycopg.rows import dict_row
from pydantic import BaseModel

app = FastAPI(title="France Weather Intelligence", version="0.1.0")
FRESHNESS_SECONDS = 30 * 60
CityId = Annotated[str, Path(max_length=80, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")]

CURRENT = """
    SELECT l.location_id, l.city, l.region, l.timezone, w.valid_at,
           w.retrieved_at, w.source, w.interval_seconds, w.readings
    FROM raw.dim_location l
    LEFT JOIN LATERAL (
        SELECT valid_at, retrieved_at, source, interval_seconds, readings
        FROM raw.weather_current
        WHERE location_id = l.location_id
        ORDER BY valid_at DESC, retrieved_at DESC, source
        LIMIT 1
    ) w ON true
    WHERE l.active
"""


class CurrentWeather(BaseModel):
    location_id: str
    city: str
    region: str
    timezone: str
    status: Literal["fresh", "stale", "unavailable"]
    valid_at: datetime | None
    retrieved_at: datetime | None
    source: str | None
    interval_seconds: int | None
    readings: dict[str, float | int | None] | None


def query(statement, parameters=()):
    try:
        with psycopg.connect(row_factory=dict_row) as connection:
            return connection.execute(statement, parameters).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(503, "Warehouse unavailable") from exc


def with_freshness(row, now):
    valid_at = row["valid_at"]
    if valid_at is None:
        status = "unavailable"
    elif (now - valid_at).total_seconds() > FRESHNESS_SECONDS:
        status = "stale"
    else:
        status = "fresh"
    return {**row, "status": status}


@app.get("/health")
def health():
    query("SELECT 1 FROM raw.dim_location LIMIT 1")
    return {"status": "ok"}


@app.get("/v1/weather/current", response_model=list[CurrentWeather])
def all_current(response: Response):
    response.headers["Cache-Control"] = "no-store"
    rows = query(CURRENT + " ORDER BY l.location_id")
    now = datetime.now(UTC)
    return [with_freshness(row, now) for row in rows]


@app.get("/v1/weather/current/{city_id}", response_model=CurrentWeather)
def city_current(
    response: Response,
    city_id: CityId,
):
    response.headers["Cache-Control"] = "no-store"
    rows = query(CURRENT + " AND l.location_id = %s", (city_id,))
    if not rows:
        raise HTTPException(404, "City not found")
    return with_freshness(rows[0], datetime.now(UTC))


Reading = str | float | int | None


class HourlyPoint(BaseModel):
    valid_at: datetime
    readings: dict[str, Reading]


class DailyPoint(BaseModel):
    local_date: date
    timezone: str
    readings: dict[str, Reading]


class Forecast(BaseModel):
    location_id: str
    source: str
    retrieved_at: datetime
    hourly: list[HourlyPoint]
    daily: list[DailyPoint]


class HistoryPoint(HourlyPoint):
    source: str
    model: str
    retrieved_at: datetime


class History(BaseModel):
    location_id: str
    start: date
    end: date
    expected_hours: int
    available_hours: int
    hourly: list[HistoryPoint]


def require_city(city_id):
    if not query(
        "SELECT 1 FROM raw.dim_location WHERE location_id = %s AND active", (city_id,),
    ):
        raise HTTPException(404, "City not found")


@app.get("/v1/weather/forecast/{city_id}", response_model=Forecast)
def city_forecast(city_id: CityId):
    require_city(city_id)
    snapshots = query("""
        SELECT snapshot_id, source, retrieved_at FROM raw.forecast_snapshot
        WHERE location_id = %s ORDER BY snapshot_id DESC LIMIT 1
    """, (city_id,))
    if not snapshots:
        raise HTTPException(404, "Forecast not yet available")
    snapshot = snapshots[0]
    key = (snapshot["snapshot_id"],)
    return {
        "location_id": city_id,
        "source": snapshot["source"],
        "retrieved_at": snapshot["retrieved_at"],
        "hourly": query("""
            SELECT valid_at, readings FROM raw.forecast_hourly
            WHERE snapshot_id = %s ORDER BY valid_at
        """, key),
        "daily": query("""
            SELECT local_date, timezone, readings FROM raw.forecast_daily
            WHERE snapshot_id = %s ORDER BY local_date
        """, key),
    }


@app.get("/v1/weather/history/{city_id}", response_model=History)
def city_history(
    city_id: CityId,
    start: Annotated[date, Query(description="First UTC date, inclusive")],
    end: Annotated[date, Query(description="Last UTC date, inclusive")],
):
    days = (end - start).days + 1
    if not 1 <= days <= 31 or end >= datetime.now(UTC).date():
        raise HTTPException(422, "Choose 1 to 31 complete UTC days in the past")
    require_city(city_id)
    lower = datetime.combine(start, time.min, tzinfo=UTC)
    upper = datetime.combine(end + timedelta(days=1), time.min, tzinfo=UTC)
    rows = query("""
        SELECT valid_at, readings, source, model, retrieved_at
        FROM raw.weather_history
        WHERE location_id = %s AND source = 'https://archive-api.open-meteo.com/v1/archive'
          AND model = 'era5' AND valid_at >= %s AND valid_at < %s
        ORDER BY valid_at
    """, (city_id, lower, upper))
    return {
        "location_id": city_id,
        "start": start,
        "end": end,
        "expected_hours": days * 24,
        "available_hours": len(rows),
        "hourly": rows,
    }


AIR_DOMAIN = "cams_europe"
AIR_SOURCE = "https://air-quality-api.open-meteo.com/v1/air-quality"
CAMS_DATASET = (
    "https://ads.atmosphere.copernicus.eu/datasets/cams-europe-air-quality-forecasts"
)
AQI_BANDS = (
    (20, "good"), (40, "fair"), (60, "moderate"), (80, "poor"), (100, "very_poor"),
)


class AirQualityPoint(HourlyPoint):
    retrieved_at: datetime
    european_aqi_category: str | None


class AirQuality(BaseModel):
    location_id: str
    domain: str
    source: str
    attribution: dict[str, str]
    current: AirQualityPoint | None
    hourly: list[AirQualityPoint]


def aqi_category(value):
    if value is None or value < 0:
        return None
    for upper, label in AQI_BANDS:
        if value <= upper:
            return label
    return "extremely_poor"


@app.get("/v1/weather/air-quality/{city_id}", response_model=AirQuality)
def city_air_quality(city_id: CityId):
    require_city(city_id)
    now = datetime.now(UTC)
    hour = now.replace(minute=0, second=0, microsecond=0)
    start = hour.replace(hour=0)
    rows = query("""
        SELECT valid_at, retrieved_at, readings FROM raw.air_quality
        WHERE location_id = %s AND source = %s AND domain = %s
          AND valid_at >= %s AND valid_at < %s
        ORDER BY valid_at
    """, (city_id, AIR_SOURCE, AIR_DOMAIN, start, start + timedelta(days=3)))
    points = [
        {**row, "european_aqi_category": aqi_category(row["readings"].get("european_aqi"))}
        for row in rows
    ]
    return {
        "location_id": city_id,
        "domain": AIR_DOMAIN,
        "source": AIR_SOURCE,
        "attribution": {"Open-Meteo": AIR_SOURCE, "CAMS Europe": CAMS_DATASET},
        "current": next((point for point in points if point["valid_at"] == hour), None),
        "hourly": points,
    }


class RegionalWeather(BaseModel):
    region: str
    local_date: date
    cities_available: int
    mean_temperature_c: float
    min_temperature_c: float
    max_temperature_c: float


@app.get("/api/v1/analytics/regional", response_model=list[RegionalWeather])
def regional_weather(day: Annotated[date, Query(description="Local calendar date")]):
    return query("""
        SELECT region, local_date, cities_available, mean_temperature_c,
               min_temperature_c, max_temperature_c
        FROM analytics.mart_regional_weather
        WHERE local_date = %s ORDER BY region
    """, (day,))
