with forecast_points as (
    select snapshot_id, 'hourly'::text as resolution, valid_at,
        null::date as local_date, null::text as timezone, readings
    from {{ source('raw', 'forecast_hourly') }}
    union all
    select snapshot_id, 'daily'::text as resolution, null::timestamptz as valid_at,
        local_date, timezone, readings
    from {{ source('raw', 'forecast_daily') }}
)
select
    s.snapshot_id, s.location_id, s.source, s.retrieved_at,
    p.resolution, p.valid_at, p.local_date, p.timezone,
    (p.readings ->> 'temperature_2m')::double precision as temperature_c,
    (p.readings ->> 'temperature_2m_min')::double precision as min_temperature_c,
    (p.readings ->> 'temperature_2m_max')::double precision as max_temperature_c,
    (p.readings ->> 'precipitation')::double precision as precipitation_mm,
    (p.readings ->> 'precipitation_sum')::double precision as precipitation_sum_mm,
    (p.readings ->> 'precipitation_probability')::double precision as precipitation_probability_pct,
    (p.readings ->> 'precipitation_probability_max')::double precision as max_precipitation_probability_pct,
    (p.readings ->> 'weather_code')::numeric as weather_code,
    (p.readings ->> 'wind_speed_10m')::double precision as wind_speed_kmh,
    (p.readings ->> 'wind_speed_10m_max')::double precision as max_wind_speed_kmh,
    (p.readings ->> 'wind_gusts_10m')::double precision as wind_gusts_kmh,
    (p.readings ->> 'wind_gusts_10m_max')::double precision as max_wind_gusts_kmh,
    (p.readings ->> 'uv_index')::double precision as uv_index,
    (p.readings ->> 'uv_index_max')::double precision as max_uv_index,
    (p.readings ->> 'sunrise')::timestamptz as sunrise_at,
    (p.readings ->> 'sunset')::timestamptz as sunset_at
from forecast_points p
join {{ source('raw', 'forecast_snapshot') }} s using (snapshot_id)
