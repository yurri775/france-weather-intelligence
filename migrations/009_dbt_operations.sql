\set ON_ERROR_STOP on
BEGIN;
GRANT SELECT ON raw.ingestion_runs TO weather_dbt;
COMMIT;
