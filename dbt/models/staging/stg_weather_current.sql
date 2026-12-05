select
    location_id, source, valid_at, retrieved_at, interval_seconds,
    {{ weather_readings('readings') }}
from {{ source('raw', 'weather_current') }}
