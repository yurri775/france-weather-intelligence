\set ON_ERROR_STOP on
BEGIN;
CREATE TABLE IF NOT EXISTS raw.forecast_snapshot (
    snapshot_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    location_id text NOT NULL REFERENCES raw.dim_location,
    source text NOT NULL,
    retrieved_at timestamptz NOT NULL,
    fingerprint text NOT NULL
);
CREATE INDEX IF NOT EXISTS forecast_snapshot_latest
    ON raw.forecast_snapshot (location_id, source, snapshot_id DESC);

CREATE TABLE IF NOT EXISTS raw.forecast_hourly (
    snapshot_id bigint NOT NULL REFERENCES raw.forecast_snapshot,
    valid_at timestamptz NOT NULL,
    readings jsonb NOT NULL,
    PRIMARY KEY (snapshot_id, valid_at)
);
CREATE TABLE IF NOT EXISTS raw.forecast_daily (
    snapshot_id bigint NOT NULL REFERENCES raw.forecast_snapshot,
    local_date date NOT NULL,
    timezone text NOT NULL,
    readings jsonb NOT NULL,
    PRIMARY KEY (snapshot_id, local_date)
);
GRANT SELECT ON raw.forecast_snapshot, raw.forecast_hourly, raw.forecast_daily
    TO weather_writer, weather_reader;
GRANT INSERT ON raw.forecast_snapshot, raw.forecast_hourly, raw.forecast_daily
    TO weather_writer;
COMMIT;
