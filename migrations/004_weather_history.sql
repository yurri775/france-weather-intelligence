\set ON_ERROR_STOP on
BEGIN;
CREATE TABLE IF NOT EXISTS raw.weather_history (
    location_id text NOT NULL REFERENCES raw.dim_location,
    valid_at timestamptz NOT NULL,
    retrieved_at timestamptz NOT NULL,
    source text NOT NULL,
    model text NOT NULL,
    interval_seconds integer NOT NULL CHECK (interval_seconds = 3600),
    readings jsonb NOT NULL CHECK (jsonb_typeof(readings) = 'object'),
    CHECK (valid_at <= retrieved_at),
    PRIMARY KEY (location_id, source, model, valid_at)
);
GRANT SELECT ON raw.weather_history TO weather_reader, weather_writer;
GRANT INSERT ON raw.weather_history TO weather_writer;
COMMIT;
