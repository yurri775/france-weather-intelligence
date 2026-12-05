select
    f.*, l.city, l.region, l.timezone as location_timezone,
    coalesce(f.local_date, (f.valid_at at time zone l.timezone)::date) as forecast_date
from {{ ref('int_forecast_latest') }} f
join {{ ref('stg_locations') }} l using (location_id)
