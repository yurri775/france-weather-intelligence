select
    l.location_id, l.city, l.region, l.timezone, l.latitude, l.longitude,
    w.valid_at, w.retrieved_at, w.source, w.interval_seconds,
    w.temperature_c, w.apparent_temperature_c, w.humidity_pct,
    w.precipitation_mm, w.rain_mm, w.snowfall_cm, w.weather_code,
    w.cloud_cover_pct, w.surface_pressure_hpa, w.wind_speed_kmh,
    w.wind_direction_deg, w.wind_gusts_kmh
from {{ ref('stg_locations') }} l
left join lateral (
    select *
    from {{ ref('stg_weather_current') }} w
    where w.location_id = l.location_id and w.valid_at <= now()
    order by w.valid_at desc, w.retrieved_at desc, w.source
    limit 1
) w on true
where l.active
