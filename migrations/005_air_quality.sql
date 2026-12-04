\set ON_ERROR_STOP on
BEGIN;
CREATE TABLE IF NOT EXISTS raw.air_quality (
    location_id text NOT NULL REFERENCES raw.dim_location,
    source text NOT NULL,
    domain text NOT NULL,
    valid_at timestamptz NOT NULL,
    retrieved_at timestamptz NOT NULL,
    readings jsonb NOT NULL CHECK (jsonb_typeof(readings) = 'object'),
    PRIMARY KEY (location_id, source, domain, valid_at)
);
GRANT SELECT ON raw.air_quality TO weather_writer, weather_reader;
GRANT INSERT ON raw.air_quality TO weather_writer;
GRANT UPDATE (retrieved_at, readings) ON raw.air_quality TO weather_writer;
COMMIT;
