select
    local_date, region, count(*) as cities_available,
    avg(mean_temperature_c) as mean_temperature_c,
    min(min_temperature_c) as min_temperature_c,
    max(max_temperature_c) as max_temperature_c
from {{ ref('mart_daily_weather') }}
where complete_day and temperature_hours = hours_available
group by local_date, region
