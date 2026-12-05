with latest_snapshot as (
    select distinct on (location_id, source)
        location_id, source, snapshot_id
    from {{ ref('stg_weather_forecast') }}
    order by location_id, source, snapshot_id desc
)
select f.*
from {{ ref('stg_weather_forecast') }} f
join latest_snapshot s using (location_id, source, snapshot_id)
