"""Interpret weather timestamps and measurements returned by the warehouse."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from fastapi import HTTPException

from .. import repository
from ..schemas.weather import Freshness, PageFilters

CURRENT_AGE = timedelta(minutes=30)
FORECAST_AGE = timedelta(hours=12)
AIR_AGE = timedelta(hours=36)
CAMS_DATASET = "https://ads.atmosphere.copernicus.eu/datasets/cams-europe-air-quality-forecasts"
ATTRIBUTION = {"Open-Meteo": repository.AIR_SOURCE, "CAMS Europe": CAMS_DATASET}
AQI_BANDS = ((20, "good"), (40, "fair"), (60, "moderate"), (80, "poor"), (100, "very_poor"))
CURRENT_UNITS = {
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
HISTORY_UNITS = {name: unit for name, unit in CURRENT_UNITS.items() if name != "wind_gusts_10m"}
FORECAST_HOURLY_UNITS = {
    **{name: CURRENT_UNITS[name] for name in (
        "temperature_2m", "precipitation", "weather_code", "wind_speed_10m", "wind_gusts_10m",
    )},
    "precipitation_probability": "%",
    "uv_index": "",
}
FORECAST_DAILY_UNITS = {
    "temperature_2m_min": "°C",
    "temperature_2m_max": "°C",
    "precipitation_sum": "mm",
    "precipitation_probability_max": "%",
    "weather_code": "wmo code",
    "wind_speed_10m_max": "km/h",
    "wind_gusts_10m_max": "km/h",
    "uv_index_max": "",
    "sunrise": "ISO 8601 UTC",
    "sunset": "ISO 8601 UTC",
}
AIR_UNITS = {
    **{name: "μg/m³" for name in (
        "pm2_5", "pm10", "nitrogen_dioxide", "ozone", "sulphur_dioxide", "carbon_monoxide",
    )},
    "european_aqi": "EAQI",
}


def freshness(stamp: datetime | None, now: datetime, max_age: timedelta) -> Freshness:
    if stamp is None or stamp > now:
        return "unavailable"
    if now - stamp > max_age:
        return "stale"
    return "fresh"


def require_city(city_id: str):
    city = repository.find_city(city_id)
    if city is None:
        raise HTTPException(404, "City not found")
    return city


def all_current():
    rows = repository.current_weather()
    now = datetime.now(UTC)
    return [{**row, "status": freshness(row["valid_at"], now, CURRENT_AGE)} for row in rows]


def current_page(filters: PageFilters):
    page = repository.city_page(filters, "current")
    now = datetime.now(UTC)
    for row in page["items"]:
        row["status"] = freshness(row["valid_at"], now, CURRENT_AGE)
    return {**page, "units": CURRENT_UNITS}


def city_current(city_id: str):
    rows = repository.current_weather(city_id)
    if not rows:
        raise HTTPException(404, "City not found")
    row = rows[0]
    return {**row, "status": freshness(row["valid_at"], datetime.now(UTC), CURRENT_AGE), "units": CURRENT_UNITS}


def city_forecast(city_id: str):
    require_city(city_id)
    snapshot = repository.forecast(city_id)
    if snapshot is None:
        raise HTTPException(404, "Forecast not yet available")
    return {
        **snapshot,
        "location_id": city_id,
        "status": freshness(snapshot["retrieved_at"], datetime.now(UTC), FORECAST_AGE),
        "hourly_units": FORECAST_HOURLY_UNITS,
        "daily_units": FORECAST_DAILY_UNITS,
    }


def city_history(city_id: str, start: date, end: date):
    days = (end - start).days + 1
    if not 1 <= days <= 31 or end >= datetime.now(UTC).date():
        raise HTTPException(422, "Choose 1 to 31 complete UTC days in the past")
    require_city(city_id)
    lower = datetime.combine(start, time.min, tzinfo=UTC)
    upper = datetime.combine(end + timedelta(days=1), time.min, tzinfo=UTC)
    rows = repository.history(city_id, lower, upper)
    expected = days * 24
    coverage = "complete" if len(rows) == expected else "partial" if rows else "unavailable"
    return {
        "location_id": city_id,
        "start": start,
        "end": end,
        "source": repository.HISTORY_SOURCE,
        "model": "era5",
        "expected_hours": expected,
        "available_hours": len(rows),
        "coverage": coverage,
        "hourly": rows,
        "units": HISTORY_UNITS,
    }


def compare_cities(city_ids: list[str], bounds: tuple[date, date] | None):
    start, end = bounds if bounds is not None else (None, None)
    cities = repository.compare_cities(city_ids, start, end)
    if len(cities) != len(city_ids):
        found = {city["location_id"] for city in cities}
        unknown = ", ".join(city_id for city_id in city_ids if city_id not in found)
        raise HTTPException(404, "City not found: " + unknown)
    now = datetime.now(UTC)
    for city in cities:
        current = None
        if city["valid_at"] is not None:
            current = {
                "valid_at": city["valid_at"],
                "retrieved_at": city["retrieved_at"],
                "source": city["source"],
                "temperature_c": city["temperature_c"],
                "status": freshness(city["valid_at"], now, CURRENT_AGE),
            }
        city["current"] = current
    return {"start": start, "end": end, "cities": cities}


def air_point(row: dict[str, Any]):
    value = row["readings"].get("european_aqi")
    category = None
    if value is not None and value >= 0:
        category = next((label for upper, label in AQI_BANDS if value <= upper), "extremely_poor")
    return {
        "valid_at": row["valid_at"],
        "retrieved_at": row["retrieved_at"],
        "readings": row["readings"],
        "european_aqi_category": category,
    }


def has_air_values(row: dict[str, Any]) -> bool:
    return row["readings"] is not None and any(row["readings"].get(key) is not None for key in AIR_UNITS)


def air_metadata():
    return {
        "domain": repository.AIR_DOMAIN,
        "source": repository.AIR_SOURCE,
        "attribution": ATTRIBUTION,
        "units": AIR_UNITS,
    }


def air_quality_page(filters: PageFilters):
    now = datetime.now(UTC)
    hour = now.replace(minute=0, second=0, microsecond=0)
    page = repository.city_page(filters, "air", hour)
    for row in page["items"]:
        row["current"] = air_point(row) if has_air_values(row) else None
        row["status"] = freshness(row["retrieved_at"] if row["current"] else None, now, AIR_AGE)
    return {**page, **air_metadata()}


def city_air_quality(city_id: str):
    require_city(city_id)
    now = datetime.now(UTC)
    hour = now.replace(minute=0, second=0, microsecond=0)
    start = hour.replace(hour=0)
    rows = repository.air_quality(city_id, start, start + timedelta(days=3))
    points = [air_point(row) for row in rows]
    current = next((point for point in points if point["valid_at"] == hour and has_air_values(point)), None)
    return {
        **air_metadata(),
        "location_id": city_id,
        "current": current,
        "status": freshness(current["retrieved_at"] if current else None, now, AIR_AGE),
        "hourly": points,
    }
