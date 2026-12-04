\set ON_ERROR_STOP on
\getenv writer_password WEATHER_WRITER_PASSWORD
\getenv reader_password WEATHER_READER_PASSWORD

BEGIN;
CREATE ROLE weather_writer LOGIN PASSWORD :'writer_password';
CREATE ROLE weather_reader LOGIN PASSWORD :'reader_password';
REVOKE CONNECT, TEMPORARY ON DATABASE weather FROM PUBLIC;
GRANT CONNECT ON DATABASE weather TO weather_writer, weather_reader;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
CREATE SCHEMA raw;

CREATE TABLE raw.dim_location (
    location_id text PRIMARY KEY,
    city text NOT NULL,
    region text NOT NULL,
    latitude double precision NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude double precision NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    timezone text NOT NULL,
    active boolean NOT NULL DEFAULT true
);

CREATE TABLE raw.weather_current (
    location_id text NOT NULL REFERENCES raw.dim_location,
    valid_at timestamptz NOT NULL,
    source text NOT NULL,
    interval_seconds integer NOT NULL CHECK (interval_seconds > 0),
    retrieved_at timestamptz NOT NULL,
    readings jsonb NOT NULL CHECK (jsonb_typeof(readings) = 'object'),
    PRIMARY KEY (location_id, valid_at, source)
);

GRANT USAGE ON SCHEMA raw TO weather_writer, weather_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA raw TO weather_writer, weather_reader;
GRANT INSERT ON raw.dim_location, raw.weather_current TO weather_writer;
GRANT UPDATE (city, region, latitude, longitude, timezone) ON raw.dim_location TO weather_writer;
COMMIT;
