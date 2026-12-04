select location_id, city, region, timezone
from {{ source('raw', 'dim_location') }}
