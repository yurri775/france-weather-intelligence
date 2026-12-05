select snapshot_id, resolution
from {{ ref('stg_weather_forecast') }}
where (resolution = 'hourly' and (valid_at is null or local_date is not null))
   or (resolution = 'daily' and (valid_at is not null or local_date is null or timezone is null))
   or precipitation_probability_pct not between 0 and 100
   or max_precipitation_probability_pct not between 0 and 100
union all
select max(snapshot_id), 'mixed snapshots'
from {{ ref('int_forecast_latest') }}
group by location_id, source
having count(distinct snapshot_id) <> 1
