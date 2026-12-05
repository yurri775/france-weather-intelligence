\set ON_ERROR_STOP on
BEGIN;
GRANT SELECT ON raw.weather_current, raw.forecast_snapshot,
    raw.forecast_hourly, raw.forecast_daily, raw.air_quality TO weather_dbt;
COMMIT;
