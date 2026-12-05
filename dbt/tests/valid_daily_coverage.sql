select location_id, local_date
from {{ ref('int_weather_daily') }}
where expected_hours not between 23 and 25
   or missing_hours < 0
   or temperature_hours > hours_available
   or complete_day is distinct from (missing_hours = 0)
