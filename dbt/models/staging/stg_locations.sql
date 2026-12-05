select location_id, city, region, timezone, latitude, longitude, active
from {{ source('raw', 'dim_location') }}
