#!/usr/bin/env bash
# Build the models on a disposable DB, with synthetic weather and DST fixtures.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
database="weather_dbt_test_$(date +%s)_$$"
docker compose exec -T postgres createdb -U weather_admin "$database"
trap 'docker compose exec -T postgres dropdb -U weather_admin "$database"' EXIT
sql() {
    docker compose exec -T postgres psql -X -Atq -v ON_ERROR_STOP=1 -U weather_admin -d "$database" "$@"
}
docker compose exec -T postgres pg_dump -U weather_admin --schema-only --schema=raw weather |
    sql > /dev/null
sql < migrations/008_dbt_sources.sql
sql < migrations/009_dbt_operations.sql
sql < migrations/011_ingestion_run_activity.sql
dbt() {
    docker compose run -T --rm --no-deps -e DBT_DBNAME="$database" dbt "$@"
}
sql <<'SQL'
CREATE SCHEMA staging AUTHORIZATION weather_dbt;
CREATE SCHEMA intermediate AUTHORIZATION weather_dbt;
CREATE SCHEMA analytics AUTHORIZATION weather_dbt;
INSERT INTO raw.dim_location (location_id, city, region, latitude, longitude, timezone)
VALUES ('test-paris', 'Paris fixture', 'Test', 48.8566, 2.3522, 'Europe/Paris');

WITH dates AS (
    SELECT day, 10 AS temperature FROM (VALUES
        (date '2026-03-29'), (date '2026-10-25'), (date '2026-10-26')
    ) t(day)
    UNION ALL
    SELECT date '2026-11-20' + n, CASE WHEN n = 7 THEN 18 ELSE 10 END
    FROM generate_series(0, 7) n
),
hours AS (
    SELECT day, temperature, hour,
           hour AT TIME ZONE 'Europe/Paris' AS local_hour
    FROM dates
    CROSS JOIN LATERAL generate_series(
        day::timestamp AT TIME ZONE 'Europe/Paris',
        ((day + 1)::timestamp AT TIME ZONE 'Europe/Paris') - interval '1 hour',
        interval '1 hour'
    ) AS hour
)
INSERT INTO raw.weather_history
    (location_id, valid_at, retrieved_at, source, model, interval_seconds, readings)
SELECT 'test-paris', hour, '2026-12-01 00:00+00', 'https://archive-api.open-meteo.com/v1/archive',
       'era5', 3600, jsonb_build_object(
           'temperature_2m', CASE WHEN local_hour <> '2026-10-26 04:00' THEN temperature END
       )
FROM hours WHERE local_hour <> '2026-10-26 05:00';

INSERT INTO raw.weather_current
    (location_id, valid_at, retrieved_at, source, interval_seconds, readings)
VALUES ('test-paris', '2026-11-28 08:00+00', '2026-11-28 08:05+00', 'fixture', 900,
        '{"temperature_2m":12.5,"relative_humidity_2m":0,"precipitation":1.25}');

INSERT INTO raw.air_quality (location_id, source, domain, valid_at, retrieved_at, readings)
VALUES ('test-paris', 'fixture', 'cams_europe', '2026-11-28 08:00+00', '2026-11-28 08:05+00',
        '{"pm2_5":3.25,"nitrogen_dioxide":6.2,"european_aqi":7}');

INSERT INTO raw.forecast_snapshot (location_id, source, retrieved_at, fingerprint)
VALUES ('test-paris', 'fixture', '2026-11-28 07:00+00', 'old'),
       ('test-paris', 'fixture', '2026-11-28 08:00+00', 'latest');

INSERT INTO raw.forecast_hourly (snapshot_id, valid_at, readings)
SELECT snapshot_id, '2026-11-28 08:00+00', '{"temperature_2m":13,"precipitation_probability":25}'
FROM raw.forecast_snapshot WHERE fingerprint = 'latest'
UNION ALL
SELECT snapshot_id, stamp, '{"temperature_2m":9}'::jsonb
FROM raw.forecast_snapshot CROSS JOIN (VALUES
    ('2026-11-28 08:00+00'::timestamptz), ('2026-11-28 09:00+00'::timestamptz)
) t(stamp)
WHERE fingerprint = 'old';

INSERT INTO raw.forecast_daily (snapshot_id, local_date, timezone, readings)
SELECT snapshot_id, '2026-11-28', 'Europe/Paris',
       '{"temperature_2m_min":7,"temperature_2m_max":13,"sunrise":"2026-11-28T07:13:00+00:00"}'
FROM raw.forecast_snapshot WHERE fingerprint = 'latest';
SQL

dbt build
sql <<'SQL'
DO $$
BEGIN
    IF (SELECT count(*) FROM intermediate.int_weather_daily
        WHERE complete_day AND ((local_date = '2026-03-29' AND hours_available = 23)
                              OR (local_date = '2026-10-25' AND hours_available = 25))) <> 2 THEN
        RAISE EXCEPTION 'DST transition days do not have the expected 23 and 25 hours';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM intermediate.int_weather_daily
        WHERE local_date = '2026-10-26' AND expected_hours = 24
          AND hours_available = 23 AND temperature_hours = 22 AND missing_hours = 1
          AND NOT complete_day
    ) THEN
        RAISE EXCEPTION 'Missing weather hour or null measurement not counted correctly';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM intermediate.int_weather_anomalies
        WHERE local_date = '2026-11-27' AND baseline_days = 7
          AND baseline_temperature_c = 10 AND temperature_deviation_c = 8 AND is_temperature_anomaly
    ) THEN
        RAISE EXCEPTION 'Temperature baseline did not flag the expected departure';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM staging.stg_weather_current WHERE temperature_c = 12.5
          AND precipitation_mm = 1.25 AND humidity_pct = 0 AND rain_mm IS NULL
          AND interval_seconds = 900
    ) OR NOT EXISTS (
        SELECT 1 FROM intermediate.int_air_quality_hourly
        WHERE pm2_5_ug_m3 = 3.25 AND no2_ug_m3 = 6.2 AND ozone_ug_m3 IS NULL AND european_aqi = 7
    ) THEN
        RAISE EXCEPTION 'Typed units or zero/null handling are inconsistent';
    END IF;
    IF (SELECT count(*) FROM intermediate.int_forecast_latest) <> 2 OR NOT EXISTS (
        SELECT 1 FROM intermediate.int_forecast_latest
        WHERE resolution = 'hourly' AND valid_at = '2026-11-28 08:00+00'
          AND temperature_c = 13 AND precipitation_probability_pct = 25
    ) OR NOT EXISTS (
        SELECT 1 FROM intermediate.int_forecast_latest
        WHERE resolution = 'daily' AND local_date = '2026-11-28'
          AND min_temperature_c = 7 AND sunrise_at = '2026-11-28 07:13+00'
    ) THEN
        RAISE EXCEPTION 'Forecast selection mixed snapshots or produced the wrong resolution';
    END IF;
END $$;

INSERT INTO raw.dim_location (location_id, city, region, latitude, longitude, timezone, active)
VALUES ('test-a', 'City A', 'Test', 48, 2, 'Europe/Paris', true),
       ('test-b', 'City B', 'Test', 48, 3, 'Europe/Paris', true),
       ('test-inactive', 'Inactive city', 'Test', 48, 4, 'Europe/Paris', false);

INSERT INTO raw.weather_history
    (location_id, valid_at, retrieved_at, source, model, interval_seconds, readings)
SELECT l.location_id, hour, '2026-11-28 08:05+00', 'https://archive-api.open-meteo.com/v1/archive',
       'era5', 3600, '{"temperature_2m":14}'
FROM raw.dim_location l
CROSS JOIN generate_series('2026-10-25 23:00+00'::timestamptz,
    '2026-10-26 22:00+00'::timestamptz, interval '1 hour') hour
WHERE l.location_id IN ('test-a', 'test-b');

INSERT INTO raw.weather_current
    (location_id, valid_at, retrieved_at, source, interval_seconds, readings)
VALUES ('test-paris', '2026-11-28 07:45+00', '2026-11-28 08:10+00', 'fixture', 900,
        '{"temperature_2m":50}'),
       ('test-paris', '2026-11-28 08:00+00', '2026-11-28 08:05+00', 'second-source', 900,
        '{"temperature_2m":52}');

CREATE TEMPORARY TABLE expected_aqi AS
SELECT '2026-11-28 09:00+00'::timestamptz + n * interval '1 hour' AS valid_at, aqi, label
FROM (VALUES (0, 0::numeric, 'good'), (1, 20, 'good'), (2, 20.1, 'fair'),
    (3, 40, 'fair'), (4, 40.1, 'moderate'), (5, 60, 'moderate'),
    (6, 60.1, 'poor'), (7, 80, 'poor'), (8, 80.1, 'very_poor'),
    (9, 100, 'very_poor'), (10, 100.1, 'extremely_poor'), (11, NULL, NULL)) t(n, aqi, label);

INSERT INTO raw.air_quality (location_id, source, domain, valid_at, retrieved_at, readings)
SELECT 'test-paris', 'fixture', 'cams_europe', valid_at, '2026-11-28 08:05+00',
    jsonb_build_object('european_aqi', aqi)
FROM expected_aqi;

DO $$
BEGIN
    IF (SELECT count(*) FROM analytics.mart_current_weather) <> 3 OR NOT EXISTS (
        SELECT 1 FROM analytics.mart_current_weather
        WHERE location_id = 'test-paris' AND temperature_c = 12.5 AND source = 'fixture'
    ) OR (SELECT count(*) FROM analytics.mart_current_weather WHERE valid_at IS NULL
          AND location_id IN ('test-a', 'test-b')) <> 2 THEN
        RAISE EXCEPTION 'Current mart did not keep the latest sample and active cities without data';
    END IF;
    IF (SELECT count(*) FROM analytics.mart_weather_extremes WHERE local_date = '2026-10-26') <> 8
        OR (SELECT count(*) FROM analytics.mart_weather_extremes WHERE local_date = '2026-10-26'
            AND location_id IN ('test-a', 'test-b') AND temperature_c = 14) <> 8 THEN
        RAISE EXCEPTION 'Extremes lost tied cities or included a partial day';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM analytics.mart_city_comparison
        WHERE local_date = '2026-10-26' AND location_id = 'test-paris'
          AND regional_cities_available = 2 AND regional_mean_temperature_c = 14
          AND temperature_vs_region_c IS NULL
    ) THEN
        RAISE EXCEPTION 'Comparison treated a partial day as complete';
    END IF;
    IF EXISTS (
        SELECT 1 FROM expected_aqi e
        LEFT JOIN analytics.mart_air_quality m USING (valid_at)
        WHERE m.location_id IS NULL OR e.label IS DISTINCT FROM m.european_aqi_category
    ) THEN
        RAISE EXCEPTION 'European AQI bands failed at a boundary or with a null reading';
    END IF;
END $$;
SQL
printf '%s\n' 'dbt fixtures verified: DST 23/25 hours, missing slot, null and zero units, temperature anomaly and latest coherent forecast.' \
    'Mart fixtures verified: latest current sample, active cities without data, complete-day eligibility, tied extremes and European AQI boundaries.'

sql <<'SQL'
INSERT INTO raw.ingestion_runs
    (run_id, pipeline_name, started_at, finished_at, status, cities_requested, cities_succeeded, error_count, owner_start)
VALUES ('00000000-0000-0000-0000-000000000001', 'weather_current_ingestion', now() - interval '1 hour',
        now() - interval '55 minutes', 'success', 2, 2, 0, now()),
       ('00000000-0000-0000-0000-000000000002', 'weather_current_ingestion', now() - interval '15 minutes',
        now() - interval '10 minutes', 'partial', 2, 1, 1, now());

DELETE FROM raw.weather_current;
INSERT INTO raw.weather_current (location_id, valid_at, retrieved_at, source, interval_seconds, readings)
VALUES ('test-paris', now() - interval '2 hours', now(), 'fixture', 900, '{}');

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM analytics.mart_pipeline_health
        WHERE run_id = '00000000-0000-0000-0000-000000000002' AND status = 'partial'
            AND duration_seconds = 300 AND last_success_at < started_at AND error_count = 1
    ) OR (SELECT count(*) FROM analytics.mart_pipeline_health WHERE status = 'not_run') <> 3 THEN
        RAISE EXCEPTION 'Pipeline health did not keep the latest attempt and previous success';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM analytics.mart_data_freshness
        WHERE location_id = 'test-paris' AND dataset = 'weather_current'
          AND status = 'stale' AND age_minutes >= 120
    ) OR NOT EXISTS (
        SELECT 1 FROM analytics.mart_data_freshness
        WHERE location_id = 'test-a' AND dataset = 'weather_current' AND status = 'missing'
    ) THEN
        RAISE EXCEPTION 'Freshness mart failed to detect a stale city and one without a sample';
    END IF;
END $$;
SQL

freshness_status=0
freshness_log=$(dbt source freshness --select source:raw.weather_current 2>&1) || freshness_status=$?
printf '%s\n' "$freshness_log"
[[ "$freshness_status" == 1 && "$freshness_log" == *'ERROR STALE freshness of raw.weather_current'* ]]

sql <<'SQL'
INSERT INTO raw.weather_current (location_id, valid_at, retrieved_at, source, interval_seconds, readings)
VALUES ('test-paris', now() - interval '5 minutes', now(), 'fixture', 900, '{}');
SQL
dbt source freshness --select source:raw.weather_current

sql <<'SQL'
INSERT INTO raw.weather_current (location_id, valid_at, retrieved_at, source, interval_seconds, readings)
VALUES ('test-b', now() + interval '30 minutes', now(), 'fixture', 900, '{}');
DO $$
BEGIN
    IF (SELECT count(*) FROM analytics.mart_data_freshness
        WHERE dataset = 'weather_current' AND (location_id, status)
           IN (('test-paris', 'fresh'), ('test-a', 'missing'), ('test-b', 'future'))) <> 3 THEN
        RAISE EXCEPTION 'Freshness mart did not distinguish fresh, missing and future current samples';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM analytics.mart_current_weather WHERE location_id = 'test-b' AND valid_at IS NULL) THEN
        RAISE EXCEPTION 'Current weather mart displayed a future sample';
    END IF;
END $$;
SQL
sql <<'SQL'
INSERT INTO raw.ingestion_runs (run_id, pipeline_name, started_at, status, cities_requested, owner_pid, owner_start)
VALUES ('00000000-0000-0000-0000-000000000003', 'weather_forecast_ingestion', now(), 'running', 2, 0, now());

INSERT INTO raw.ingestion_runs (run_id, pipeline_name, started_at, status, cities_requested, owner_pid, owner_start)
SELECT '00000000-0000-0000-0000-000000000004', 'air_quality_ingestion', now(), 'running', 2, pid, backend_start
FROM pg_stat_activity WHERE pid = pg_backend_pid();

SET ROLE weather_dbt;
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM analytics.mart_pipeline_health
        WHERE run_id = '00000000-0000-0000-0000-000000000003'
          AND status = 'interrupted' AND finished_at IS NULL AND duration_seconds IS NULL
    ) OR NOT EXISTS (
        SELECT 1 FROM analytics.mart_pipeline_health
        WHERE run_id = '00000000-0000-0000-0000-000000000004' AND status = 'running'
    ) THEN
        RAISE EXCEPTION 'Pipeline health did not distinguish a live owner and an orphaned run';
    END IF;
END $$;
RESET ROLE;
SQL
printf '%s\n' 'Operations fixtures verified: partial and interrupted runs, stale source recovery, and future samples excluded from current weather.'
