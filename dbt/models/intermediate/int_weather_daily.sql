select
    h.location_id,
    (h.valid_at at time zone l.timezone)::date as local_date,
    count(*) as hours_available,
    count(h.temperature_c) as temperature_hours,
    avg(h.temperature_c) as mean_temperature_c,
    min(h.temperature_c) as min_temperature_c,
    max(h.temperature_c) as max_temperature_c
from {{ ref('stg_weather_history') }} h
join {{ ref('stg_locations') }} l using (location_id)
group by 1, 2
