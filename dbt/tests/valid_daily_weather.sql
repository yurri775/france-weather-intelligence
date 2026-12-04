select location_id, local_date
from {{ ref('mart_daily_weather') }}
group by location_id, local_date
having count(*) <> 1
    or min(hours_available) < 1 or max(hours_available) > 25
    or max(temperature_hours - hours_available) > 0
    or min(mean_temperature_c - min_temperature_c) < -0.000001
    or min(max_temperature_c - mean_temperature_c) < -0.000001
