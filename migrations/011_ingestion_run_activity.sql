\set ON_ERROR_STOP on
BEGIN;
CREATE OR REPLACE FUNCTION raw.ingestion_run_active(owner_pid integer, owner_start timestamptz)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog
AS $$
    SELECT EXISTS (
        SELECT 1 FROM pg_stat_activity
        WHERE pid = owner_pid AND backend_start = owner_start
    );
$$;
REVOKE ALL ON FUNCTION raw.ingestion_run_active(integer, timestamptz) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION raw.ingestion_run_active(integer, timestamptz) TO weather_dbt, weather_reader;
COMMIT;
