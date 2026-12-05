select
    location_id, source, domain, valid_at, retrieved_at,
    (readings ->> 'pm2_5')::double precision as pm2_5_ug_m3,
    (readings ->> 'pm10')::double precision as pm10_ug_m3,
    (readings ->> 'nitrogen_dioxide')::double precision as no2_ug_m3,
    (readings ->> 'ozone')::double precision as ozone_ug_m3,
    (readings ->> 'sulphur_dioxide')::double precision as so2_ug_m3,
    (readings ->> 'carbon_monoxide')::double precision as co_ug_m3,
    (readings ->> 'european_aqi')::double precision as european_aqi
from {{ source('raw', 'air_quality') }}
