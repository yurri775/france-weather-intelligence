with pipelines(pipeline_name) as (
    values ('weather_current_ingestion'), ('weather_forecast_ingestion'),
           ('weather_history_backfill'), ('air_quality_ingestion')
)
select
    p.pipeline_name, latest.run_id,
    case
        when latest.status = 'running' and not latest.is_running then 'interrupted'
        else coalesce(latest.status, 'not_run')
    end as status,
    latest.started_at, latest.finished_at,
    extract(epoch from (
        coalesce(latest.finished_at, case when latest.is_running then now() end) - latest.started_at
    )) as duration_seconds,
    success.finished_at as last_success_at,
    latest.records_received, latest.records_inserted, latest.records_updated,
    latest.records_unchanged, latest.cities_requested, latest.cities_succeeded, latest.error_count
from pipelines p
left join lateral (
    select r.*,
        case when r.status = 'running' then raw.ingestion_run_active(r.owner_pid, r.owner_start)
             else false end as is_running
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
