\set ON_ERROR_STOP on
BEGIN;
CREATE TABLE IF NOT EXISTS raw.open_meteo_usage (
    minute timestamptz PRIMARY KEY,
    units integer NOT NULL CHECK (units > 0),
    attempts integer NOT NULL CHECK (attempts > 0)
);
GRANT SELECT, INSERT ON raw.open_meteo_usage TO weather_writer;
GRANT UPDATE (units, attempts) ON raw.open_meteo_usage TO weather_writer;
GRANT SELECT ON raw.open_meteo_usage TO weather_reader;
COMMIT;
