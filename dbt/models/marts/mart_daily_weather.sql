select
    d.location_id, l.city, l.region, d.local_date,
    d.hours_available, d.temperature_hours,
    d.min_temperature_c, d.mean_temperature_c, d.max_temperature_c,
    d.complete_day
from {{ ref('int_weather_daily') }} d
join {{ ref('stg_locations') }} l using (location_id)
