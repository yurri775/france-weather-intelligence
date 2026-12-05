with daily as (
    select
        location_id, local_date, timezone,
        count(*) as hours_available,
        count(temperature_c) as temperature_hours,
        avg(temperature_c) as mean_temperature_c,
        min(temperature_c) as min_temperature_c,
        max(temperature_c) as max_temperature_c,
        (extract(epoch from (
            ((local_date + 1)::timestamp at time zone timezone)
            - (local_date::timestamp at time zone timezone)
        )) / 3600)::integer as expected_hours
    from {{ ref('int_weather_hourly') }}
    group by location_id, local_date, timezone
)
select daily.*, expected_hours - hours_available as missing_hours,
    hours_available = expected_hours as complete_day
from daily
