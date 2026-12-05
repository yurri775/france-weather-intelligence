select
    location_id, source, model, valid_at, retrieved_at, interval_seconds,
    {{ weather_readings('readings') }}
from {{ source('raw', 'weather_history') }}
where model = 'era5' and interval_seconds = 3600
  and source = 'https://archive-api.open-meteo.com/v1/archive'
