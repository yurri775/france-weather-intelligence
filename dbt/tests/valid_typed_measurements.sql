select 'weather_current' as dataset, location_id, valid_at
from {{ ref('stg_weather_current') }}
where humidity_pct not between 0 and 100 or cloud_cover_pct not between 0 and 100
   or precipitation_mm < 0 or temperature_c not between -100 and 65
union all
select 'era5', location_id, valid_at
from {{ ref('int_weather_hourly') }}
where valid_at <> date_trunc('hour', valid_at)
   or humidity_pct not between 0 and 100 or precipitation_mm < 0
union all
select 'air_quality', location_id, valid_at
from {{ ref('int_air_quality_hourly') }}
where valid_at <> date_trunc('hour', valid_at) or european_aqi < 0
   or pm2_5_ug_m3 < 0 or pm10_ug_m3 < 0 or no2_ug_m3 < 0
   or ozone_ug_m3 < 0 or so2_ug_m3 < 0 or co_ug_m3 < 0
