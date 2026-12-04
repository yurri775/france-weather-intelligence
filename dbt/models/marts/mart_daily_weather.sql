select
    d.location_id, l.city, l.region, d.local_date,
    d.hours_available, d.temperature_hours,
    d.min_temperature_c, d.mean_temperature_c, d.max_temperature_c,
    d.hours_available = extract(epoch from (
        ((d.local_date + 1)::timestamp at time zone l.timezone)
        - (d.local_date::timestamp at time zone l.timezone)
    )) / 3600 as complete_day
from {{ ref('int_weather_daily') }} d
join {{ ref('stg_locations') }} l using (location_id)
