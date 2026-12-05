select
    h.*,
    l.timezone,
    (h.valid_at at time zone l.timezone)::date as local_date
from {{ ref('stg_weather_history') }} h
join {{ ref('stg_locations') }} l using (location_id)
