# PostgreSQL warehouse

Run these commands from the repository root in WSL.

```sh
bash scripts/init-env.sh
docker compose up -d --wait postgres
docker compose run --build --rm collector
docker compose run --rm collector --city paris
```

The initialization script creates an ignored `.env` with separate admin, writer, reader and dbt passwords. PostgreSQL 16 runs on the internal Compose network with a named volume. The collector uses Python 3.13 and psycopg 3.3.9. Its second network provides HTTPS access to Open-Meteo. The old SQLite command remains available for local troubleshooting and its existing samples stay in their original database. PostgreSQL starts collecting new samples on the first run.

The initial SQL migration runs when the PostgreSQL volume is empty. The admin owns the schema, the writer can synchronize locations and insert samples, and the reader can query both tables. Date columns use `timestamptz`. The current sample key includes location, validity time and source.

## Current-condition revisions

Open-Meteo can revise values for the same validity time. The collector updates the stored sample when a newer retrieval changes its readings or interval. The validity time and source stay fixed. Identical responses retain the same row and retrieval timestamp. The journal counts revised rows separately from inserts and unchanged samples.

Apply migration 010 to an existing warehouse before using the updated collector. Fresh volumes apply it during initialization.

```sh
docker compose exec -T postgres psql -X -U weather_admin -d weather < migrations/010_current_revisions.sql
```

## Inspect data

```sh
docker compose exec postgres psql -U weather_admin -d weather -c \
  'SELECT location_id, valid_at, readings FROM raw.weather_current ORDER BY valid_at DESC LIMIT 20;'
```

## Collector activity in an existing warehouse

Migration 011 lets the pipeline health view verify whether a run still owns the PostgreSQL connection. Existing volumes need the migration before rebuilding the dbt models. The Airflow startup script applies it automatically.

```sh
docker compose exec -T postgres psql -X -U weather_admin -d weather < migrations/011_ingestion_run_activity.sql
docker compose run --rm dbt run --select mart_pipeline_health
```

## Backup and restore

The archive includes the raw observations, ingestion journal, analytics views, ownership and database grants. Restore it on a PostgreSQL instance initialized with the same role names. PostgreSQL passwords are configured by the destination environment.

```sh
mkdir -p data
(umask 077; set -o noclobber; docker compose exec -T postgres pg_dump -U weather_admin -Fc weather > data/weather.dump)
```

For a restore check, use a fresh database inside the same PostgreSQL service and restore the dump there. Keep the existing warehouse available while checking the restored counts.

```sh
docker compose exec -T postgres createdb -U weather_admin weather_restore
docker compose exec -T postgres pg_restore -U weather_admin -d weather_restore \
  --single-transaction --exit-on-error < data/weather.dump
docker compose exec -T postgres psql -X -v ON_ERROR_STOP=1 -U weather_admin -d weather_restore -c \
  'SET ROLE weather_reader; SELECT count(*) FROM raw.weather_current; SELECT count(*) FROM analytics.mart_pipeline_health;'
```

After a full collection, run `bash scripts/check-warehouse.sh` for a restore in a temporary database. The isolated installation check in the [README](../README.md) also compares restored observation rows, the ingestion journal and analytics access. Use a copy with collection stopped for an exact comparison with the source database.

For a measured restore into a separate database, run:

```sh
python3 scripts/check-restore.py --output data/demo/restore.json
```

The script dumps the active warehouse, restores it into a separate `weather_restore_*` database, compares the fingerprints of the nine raw tables, checks the observation/journal counts and `weather_reader` grants, then drops only that temporary database. With an isolated deployment project, pass `--project <nom-du-projet>`. The measured results are recorded in [Déploiement, panne et restauration](deploiement-demo.md).

## Seven-day forecasts

On an existing warehouse, apply the migration once before the first forecast collection. A fresh volume applies it during initialization.

```sh
docker compose up -d --wait postgres
docker compose exec -T postgres psql -U weather_admin -d weather \
  -f /docker-entrypoint-initdb.d/002_forecast.sql
docker compose run --build --rm collector --forecast
```

A snapshot contains 168 UTC hourly points from the hour of collection and seven calendar days in the city's timezone. Sunrise and sunset values are converted to UTC independently for each date. The collection timestamp records retrieval, and the same payload as the latest snapshot does not create another snapshot. A changed payload creates a new snapshot.

Display the daily forecast from the latest Paris snapshot without opening the `psql` pager.

```sh
docker compose exec postgres psql -P pager=off -U weather_admin -d weather -c "
SELECT local_date, readings->>'temperature_2m_min' AS min_c,
       readings->>'temperature_2m_max' AS max_c,
       readings->>'precipitation_probability_max' AS rain_probability_pct
FROM raw.forecast_daily
WHERE snapshot_id = (
    SELECT snapshot_id FROM raw.forecast_snapshot
    WHERE location_id = 'paris' ORDER BY snapshot_id DESC LIMIT 1
)
ORDER BY local_date;"
```

Airflow refreshes forecasts hourly. Each collection makes two requests per city before retries, and Open-Meteo's equivalent-call accounting can differ from the HTTP request count.

## Open-Meteo request budget

For an existing warehouse, apply migration 003 before rebuilding the collector.

```sh
docker compose up -d --wait postgres
docker compose exec -T postgres psql -U weather_admin -d weather \
  -f /docker-entrypoint-initdb.d/003_api_budget.sql
docker compose build collector
```

The PostgreSQL collector reserves budget before each HTTP attempt, including retries. Collectors sharing the same database serialize reservations with a transaction lock. Usage is stored in minute buckets and boundary buckets are counted conservatively. The defaults are 480, 4,000, 8,000 and 240,000 estimated calls per minute, hour, day and rolling 31 days. Set lower limits with `OPEN_METEO_BUDGET_MINUTE`, `OPEN_METEO_BUDGET_HOUR`, `OPEN_METEO_BUDGET_DAY` and `OPEN_METEO_BUDGET_MONTH`.

A current-weather request uses an estimated 1.20 calls. The two forecast requests for one city use 2.00 combined before retries. The estimate follows the [provider's documented accounting](https://open-meteo.com/en/pricing). Usage from the legacy SQLite command or other clients is outside this warehouse budget.

If budget is insufficient, the collector stops before sending the request. Previously committed city data remains available. Scheduling and automatic adjustment of collection frequency are pending.

```sql
SELECT minute, attempts, units / 100.0 AS estimated_calls
FROM raw.open_meteo_usage
ORDER BY minute DESC
LIMIT 20;
```

## ERA5 weather history

For an existing warehouse, apply migration 004 before collecting. A new volume applies it during initialization.

```sh
docker compose up -d --wait postgres
docker compose exec -T postgres psql -U weather_admin -d weather \
  -f /docker-entrypoint-initdb.d/004_weather_history.sql
docker compose run --build --rm collector --history
```

The default loads 30 complete UTC dates, ending seven days before the current UTC date to allow for [ERA5 publication latency](https://open-meteo.com/en/docs/historical-weather-api). The rows are hourly reanalysis estimates. Their model and source are stored alongside the valid and retrieved timestamps.

Use an explicit inclusive range to resume the same period on a later day.

```sh
docker compose run --rm collector --history --start 2026-10-28 --end 2026-11-26
```

Add `--city paris` to select one city. Each window of up to 14 days is committed separately. A retry skips windows that already have every expected hour for the same city, source and model. Archive requests share the same PostgreSQL budget as current weather and forecasts.

```sh
docker compose exec postgres psql -P pager=off -U weather_admin -d weather -c "
SELECT location_id, count(*) AS hourly_samples, min(valid_at), max(valid_at)
FROM raw.weather_history
GROUP BY location_id ORDER BY location_id;"
```

## History retention and budget recovery

Run `bash scripts/retain-history.sh 90` to count archive rows older than 90 UTC days. Add `--apply` to delete those rows from PostgreSQL. Choose the number of days for each run. Run maintenance after active backfills finish, since a backfill can collect older dates again. This command targets the hourly history table and requires the database administrator.

When a shared quota window is full, the collector reports the earliest retry time based on existing reservations and exits with status 3. The periodic current-weather collector sleeps until that time if it is later than its normal ten-minute interval. Re-run a historical collection with the same dates to skip complete windows and resume at the first missing window.

`bash scripts/check-run-log.sh --lifecycle` exercises two concurrent collectors, interruption and resume, and retention in disposable PostgreSQL databases.

## Ingestion run journal

Apply migration 007 to an existing warehouse before upgrading the collector.

```sh
docker compose up -d --wait postgres
docker compose exec -T postgres psql -U weather_admin -d weather -f /docker-entrypoint-initdb.d/007_ingestion_runs.sql
docker compose build collector
bash scripts/start-airflow-weather.sh
```

Each PostgreSQL collector invocation creates a distinct run after argument validation and database connection. `records_received` counts validated weather points handed to storage. An upstream exception with no valid points increments `error_count`. The latter counts failed city operations and terminal exceptions. Identical repeat points count as unchanged. Current readings revised by the source count as updates. A skipped complete history window contributes no received points. Forecast counters include hourly and daily points. Location synchronization and snapshot metadata are excluded.

The writer commits insert, update and unchanged counters with the corresponding data writes. A successful city is counted once. A failed storage transaction can leave received points without a committed outcome. Quota exhaustion is a distinct terminal status. If the collector process disappears, the next run reconciles abandoned sessions as interrupted. In that case the finish timestamp records detection.

```sql
SELECT run_id, pipeline_name, started_at, finished_at, status, records_received,
       records_inserted, records_updated, records_unchanged, cities_succeeded, error_count
FROM raw.ingestion_runs ORDER BY started_at DESC LIMIT 10;
```

Run `bash scripts/check-run-log.sh` to reproduce the acceptance checks. It provisions a new schema-only test database, exercises the collector with synthetic upstream fixtures and removes that test database on exit.
