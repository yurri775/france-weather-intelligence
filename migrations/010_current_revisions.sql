\set ON_ERROR_STOP on
BEGIN;
GRANT UPDATE (interval_seconds, retrieved_at, readings) ON raw.weather_current TO weather_writer;
COMMIT;
