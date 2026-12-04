\set ON_ERROR_STOP on
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM raw.dim_location l
        LEFT JOIN LATERAL (
            SELECT snapshot_id FROM raw.forecast_snapshot s
            WHERE s.location_id = l.location_id ORDER BY snapshot_id DESC LIMIT 1
        ) latest ON true
        WHERE l.active AND (
            (SELECT count(*) FROM raw.forecast_hourly h WHERE h.snapshot_id = latest.snapshot_id) <> 168
            OR
            (SELECT count(*) FROM raw.forecast_daily d WHERE d.snapshot_id = latest.snapshot_id) <> 7
        )
    ) THEN
        RAISE EXCEPTION 'At least one active city lacks a complete forecast';
    END IF;
END $$;
SELECT (SELECT count(DISTINCT location_id) FROM raw.forecast_snapshot) AS cities,
       (SELECT count(*) FROM raw.forecast_snapshot) AS snapshots,
       (SELECT count(*) FROM raw.forecast_hourly) AS hourly_points,
       (SELECT count(*) FROM raw.forecast_daily) AS daily_points;
