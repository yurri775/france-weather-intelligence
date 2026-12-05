"""Collect current conditions into the PostgreSQL warehouse."""

import argparse
import logging
from contextlib import closing
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import UUID
from zoneinfo import ZoneInfoNotFoundError

import psycopg
from psycopg.types.json import Jsonb

from ingestion.weather.air_quality import AIR_HOST, AIR_PATH, fetch_air_quality, store_air_quality
from ingestion.weather.current import CONFIG, SOURCE, OpenMeteo, load_cities

from ingestion.weather.forecast import fetch_forecast, store_forecast
from ingestion.weather.history import ARCHIVE_HOST, ARCHIVE_PATH, backfill, history_dates
from ingestion.weather.quota import DatabaseBudget, QuotaExceeded, configured_limits

from ingestion.weather.run_log import IngestionRun

LOG = logging.getLogger(__name__)


def sync_locations(database, cities):
    with database.transaction(), database.cursor() as cursor:
        cursor.executemany("""
            INSERT INTO raw.dim_location
                (location_id, city, region, latitude, longitude, timezone)
            VALUES (%(id)s, %(city)s, %(region)s, %(latitude)s, %(longitude)s, %(timezone)s)
            ON CONFLICT (location_id) DO UPDATE SET
                city = EXCLUDED.city, region = EXCLUDED.region,
                latitude = EXCLUDED.latitude, longitude = EXCLUDED.longitude,
                timezone = EXCLUDED.timezone
        """, cities)


def store_sample(database, city_id, valid_at, interval, values, retrieved_at: datetime):
    key = (city_id, datetime.fromisoformat(valid_at), SOURCE)
    readings = Jsonb(values)
    with database.transaction():
        result = database.execute("""
            INSERT INTO raw.weather_current
                (location_id, valid_at, source, interval_seconds, retrieved_at, readings)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (location_id, valid_at, source) DO NOTHING
        """, (*key, interval, retrieved_at, readings))
        if result.rowcount:
            return 1, 0
        revision = database.execute("""
            UPDATE raw.weather_current
            SET interval_seconds = %(interval)s, retrieved_at = %(retrieved_at)s, readings = %(readings)s
            WHERE (location_id, valid_at, source) = (%(city_id)s, %(valid_at)s, %(source)s)
              AND retrieved_at < %(retrieved_at)s
              AND (interval_seconds, readings) IS DISTINCT FROM (%(interval)s, %(readings)s::jsonb)
        """, {
            "city_id": key[0], "valid_at": key[1], "source": key[2],
            "interval": interval, "retrieved_at": retrieved_at, "readings": readings,
        })
        return 0, revision.rowcount


def main(argv: list[str] | None = None, *, raise_on_quota=False, run_id: UUID | None = None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument("--city", action="append", help="Collect only the selected city ID")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--forecast", action="store_true", help="Collect seven-day forecasts")
    mode.add_argument("--history", action="store_true", help="Backfill 30 days of ERA5 history")
    mode.add_argument("--air-quality", action="store_true", help="Collect CAMS Europe air quality")
    parser.add_argument("--start", type=date.fromisoformat, help="First history date in UTC")
    parser.add_argument("--end", type=date.fromisoformat, help="Last history date in UTC")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        if not args.history and (args.start or args.end):
            parser.error("--start and --end require --history")
        dates = history_dates(args.start, args.end) if args.history else None
        endpoint = {"host": ARCHIVE_HOST, "path": ARCHIVE_PATH} if dates else {}
        if args.air_quality:
            endpoint = {"host": AIR_HOST, "path": AIR_PATH}
        cities = load_cities(args.config)
        if args.city:
            unknown = set(args.city) - {city["id"] for city in cities}
            if unknown:
                parser.error(f"Unknown cities: {', '.join(sorted(unknown))}")
            cities = [city for city in cities if city["id"] in args.city]

        pipeline = "weather_current_ingestion"
        if dates:
            pipeline = "weather_history_backfill"
        elif args.air_quality:
            pipeline = "air_quality_ingestion"
        elif args.forecast:
            pipeline = "weather_forecast_ingestion"
        with (
            psycopg.connect(autocommit=True) as database,
            closing(OpenMeteo(
                reserve=DatabaseBudget(database, configured_limits()).reserve, **endpoint,
            )) as client,
            IngestionRun(database, pipeline, len(cities), run_id=run_id) as run,
        ):
            sync_locations(database, cities)
            failed = skipped = 0
            for city in cities:
                try:
                    if dates:
                        _, resumed = backfill(database, client, city, *dates, run=run)
                        skipped += resumed
                        run.city_finished(True)
                        continue
                    if args.air_quality:
                        air_quality = fetch_air_quality(client, city)
                        received = len(air_quality)
                    elif args.forecast:
                        hours, days = fetch_forecast(client, city)
                        received = len(hours) + len(days)
                    else:
                        valid_at, interval, values = client.current(city)
                        retrieved_at = datetime.now(UTC)
                        received = 1
                except QuotaExceeded:
                    LOG.info("quota_stop run_id=%s", run.id)
                    raise
                except (RuntimeError, ValueError) as exc:
                    LOG.error("city=%s error=%s", city["id"], exc)
                    failed += 1
                    run.city_finished(False)
                    continue
                run.received(received)
                with database.transaction():
                    updated = 0
                    if args.air_quality:
                        added, updated = store_air_quality(database, city, air_quality)
                    elif args.forecast:
                        added = store_forecast(database, city, hours, days)
                    else:
                        added, updated = store_sample(
                            database, city["id"], valid_at, interval, values, retrieved_at,
                        )
                    run.written(received, added, updated)
                    run.city_finished(True)
            totals = database.execute("""
                SELECT records_inserted, records_updated FROM raw.ingestion_runs WHERE run_id = %s
            """, (run.id,)).fetchone()
            if totals is None:
                raise ValueError(f"Missing ingestion run: {run.id}")
            inserted, revised = totals
        if dates:
            LOG.info("history_start=%s history_end=%s windows_skipped=%s", *dates, skipped)
        if args.air_quality:
            LOG.info("cities=%s written=%s failed=%s", len(cities), inserted + revised, failed)
        else:
            LOG.info("cities=%s inserted=%s revised=%s failed=%s", len(cities), inserted, revised, failed)
        return int(failed > 0)
    except QuotaExceeded as exc:
        LOG.warning("%s", exc)
        if raise_on_quota:
            raise
        return 3
    except (OSError, ValueError, ZoneInfoNotFoundError, psycopg.Error) as exc:
        LOG.error("Collection stopped: %s", exc)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
