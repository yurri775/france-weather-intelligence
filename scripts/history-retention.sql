\set ON_ERROR_STOP on
BEGIN;
SET LOCAL TIME ZONE 'UTC';
SELECT transaction_timestamp() - make_interval(days => :'days'::integer) AS cutoff \gset
\if :apply
WITH removed AS (
    DELETE FROM raw.weather_history
    WHERE valid_at < :'cutoff'::timestamptz
    RETURNING 1
)
SELECT count(*) FROM removed;
\else
SELECT count(*) FROM raw.weather_history WHERE valid_at < :'cutoff'::timestamptz;
\endif
COMMIT;
