"""Fetch hourly CAMS Europe air-quality estimates via Open-Meteo."""

from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

from ingestion.weather.forecast import parse_series, utc_hour

AIR_HOST = "air-quality-api.open-meteo.com"
AIR_PATH = "/v1/air-quality"
SOURCE = f"https://{AIR_HOST}{AIR_PATH}"
DOMAIN = "cams_europe"
DAYS = 3
UNITS = {
    "pm2_5": "μg/m³",
    "pm10": "μg/m³",
    "nitrogen_dioxide": "μg/m³",
    "ozone": "μg/m³",
    "sulphur_dioxide": "μg/m³",
    "carbon_monoxide": "μg/m³",
    "european_aqi": "EAQI",
}


def fetch_air_quality(client, city):
    response = client.request(city, urlencode({
        "latitude": city["latitude"], "longitude": city["longitude"],
        "forecast_days": DAYS, "domains": DOMAIN, "timezone": "GMT",
        "hourly": ",".join(UNITS),
    }))
    if not isinstance(response, dict) or response.get("utc_offset_seconds") != 0:
        raise ValueError("Expected UTC air-quality data")
    return parse_series(
        response, "hourly", UNITS,
        utc_hour,
        timedelta(hours=1), DAYS * 24,
    )


def store_air_quality(database, city, rows):
    from psycopg.types.json import Jsonb

    retrieved_at = datetime.now(UTC)
    records = [
        (city["id"], SOURCE, DOMAIN, stamp, retrieved_at, Jsonb(readings))
        for stamp, readings in rows
    ]
    with database.transaction(), database.cursor() as cursor:
        cursor.executemany("""
            INSERT INTO raw.air_quality
                (location_id, source, domain, valid_at, retrieved_at, readings)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (location_id, source, domain, valid_at) DO NOTHING
        """, records)
        inserted = cursor.rowcount
        cursor.executemany("""
            UPDATE raw.air_quality SET retrieved_at = %s, readings = %s
            WHERE location_id = %s AND source = %s AND domain = %s AND valid_at = %s
              AND retrieved_at < %s AND readings IS DISTINCT FROM %s
        """, [(retrieved, values, place, source, domain, stamp, retrieved, values)
              for place, source, domain, stamp, retrieved, values in records])
        revised = cursor.rowcount
        # Verification may be newer even when the provider returns the same values.
        cursor.executemany("""
            UPDATE raw.air_quality SET retrieved_at = %s
            WHERE location_id = %s AND source = %s AND domain = %s AND valid_at = %s
              AND retrieved_at < %s AND readings IS NOT DISTINCT FROM %s
        """, [(retrieved, place, source, domain, stamp, retrieved, values)
              for place, source, domain, stamp, retrieved, values in records])
        return inserted, revised
