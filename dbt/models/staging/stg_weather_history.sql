select
    location_id,
    valid_at,
    (readings ->> 'temperature_2m')::double precision as temperature_c
from {{ source('raw', 'weather_history') }}
where model = 'era5' and interval_seconds = 3600
  and source = 'https://archive-api.open-meteo.com/v1/archive'
