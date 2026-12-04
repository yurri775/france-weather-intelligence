\set ON_ERROR_STOP on
BEGIN;
CREATE TABLE IF NOT EXISTS raw.ingestion_runs (
    run_id uuid PRIMARY KEY,
    pipeline_name text NOT NULL,
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    finished_at timestamptz,
    status text NOT NULL DEFAULT 'running' CHECK
        (status IN ('running','success','partial','failed','quota_exceeded','interrupted')),
    records_received bigint NOT NULL DEFAULT 0,
    records_inserted bigint NOT NULL DEFAULT 0,
    records_updated bigint NOT NULL DEFAULT 0,
    records_unchanged bigint NOT NULL DEFAULT 0,
    cities_requested integer NOT NULL CHECK (cities_requested > 0),
    cities_succeeded integer NOT NULL DEFAULT 0,
    error_count integer NOT NULL DEFAULT 0,
    owner_pid integer NOT NULL DEFAULT pg_backend_pid(),
    owner_start timestamptz NOT NULL,
    CHECK ((status = 'running') = (finished_at IS NULL)),
    CHECK (records_received >= records_inserted + records_updated + records_unchanged)
);
CREATE INDEX IF NOT EXISTS ingestion_runs_pipeline_time
    ON raw.ingestion_runs (pipeline_name, started_at DESC);
GRANT SELECT ON raw.ingestion_runs TO weather_reader, weather_writer;
GRANT INSERT, UPDATE ON raw.ingestion_runs TO weather_writer;
COMMIT;
