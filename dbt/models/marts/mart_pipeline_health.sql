with pipelines(pipeline_name) as (
    values ('weather_current_ingestion'), ('weather_forecast_ingestion'),
           ('weather_history_backfill'), ('air_quality_ingestion')
)
select
    p.pipeline_name, latest.run_id, coalesce(latest.status, 'not_run') as status,
    latest.started_at, latest.finished_at,
    extract(epoch from (coalesce(latest.finished_at, now()) - latest.started_at)) as duration_seconds,
    success.finished_at as last_success_at,
    latest.records_received, latest.records_inserted, latest.records_updated,
    latest.records_unchanged, latest.cities_requested, latest.cities_succeeded, latest.error_count
from pipelines p
left join lateral (
    select *
    from {{ source('raw', 'ingestion_runs') }} r
    where r.pipeline_name = p.pipeline_name
    order by r.started_at desc, r.run_id desc
    limit 1
) latest on true
left join lateral (
    select max(r.finished_at) as finished_at
    from {{ source('raw', 'ingestion_runs') }} r
    where r.pipeline_name = p.pipeline_name and r.status = 'success'
) success on true
