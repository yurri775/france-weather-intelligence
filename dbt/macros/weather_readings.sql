{% macro weather_readings(column) %}
    ({{ column }} ->> 'temperature_2m')::double precision as temperature_c,
    ({{ column }} ->> 'apparent_temperature')::double precision as apparent_temperature_c,
    ({{ column }} ->> 'relative_humidity_2m')::double precision as humidity_pct,
    ({{ column }} ->> 'precipitation')::double precision as precipitation_mm,
    ({{ column }} ->> 'rain')::double precision as rain_mm,
    ({{ column }} ->> 'snowfall')::double precision as snowfall_cm,
    ({{ column }} ->> 'weather_code')::numeric as weather_code,
    ({{ column }} ->> 'cloud_cover')::double precision as cloud_cover_pct,
    ({{ column }} ->> 'surface_pressure')::double precision as surface_pressure_hpa,
    ({{ column }} ->> 'wind_speed_10m')::double precision as wind_speed_kmh,
    ({{ column }} ->> 'wind_direction_10m')::double precision as wind_direction_deg,
    ({{ column }} ->> 'wind_gusts_10m')::double precision as wind_gusts_kmh
{% endmacro %}
