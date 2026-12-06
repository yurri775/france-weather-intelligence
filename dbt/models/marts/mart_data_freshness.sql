with active_cities as (
    select location_id, city, region from {{ ref('stg_locations') }} where active
), latest_by_city as (
    select
        l.*, w.valid_at as current_at, f.retrieved_at as forecast_at,
        h.valid_at as history_at, a.retrieved_at as air_at
    from active_cities l
    left join lateral (
        select max(s.valid_at) as valid_at
        from {{ ref('stg_weather_current') }} s
        where s.location_id = l.location_id
    ) w on true
    left join lateral (
        select max(s.retrieved_at) as retrieved_at
        from {{ source('raw', 'forecast_snapshot') }} s
        where s.location_id = l.location_id
    ) f on true
    left join lateral (
        select max(s.valid_at) as valid_at
        from {{ ref('stg_weather_history') }} s
        where s.location_id = l.location_id
    ) h on true
    left join lateral (
        select max(s.retrieved_at) as retrieved_at
        from {{ ref('stg_air_quality') }} s
        where s.location_id = l.location_id and s.domain = 'cams_europe'
          and s.source = 'https://air-quality-api.open-meteo.com/v1/air-quality'
          and s.valid_at = date_trunc('hour', now(), 'UTC')
          and coalesce(s.european_aqi, s.pm2_5_ug_m3, s.pm10_ug_m3, s.no2_ug_m3,
                       s.ozone_ug_m3, s.so2_ug_m3, s.co_ug_m3) is not null
    ) a on true
)
select
    l.location_id, l.city, l.region, d.dataset, d.data_at, d.max_age_minutes,
    extract(epoch from (now() - d.data_at)) / 60 as age_minutes,
    case
        when d.data_at is null then 'missing'
        when d.data_at > now() then 'future'
        when now() - d.data_at > make_interval(mins => d.max_age_minutes) then 'stale'
        else 'fresh'
    end as status
from latest_by_city l
cross join lateral (values
    ('weather_current', l.current_at, {{ env_var('WEATHER_CURRENT_MAX_AGE_MINUTES', '45') | as_number }}),
    ('weather_forecast', l.forecast_at, {{ var('forecast_max_age_minutes') }}),
    ('weather_history', l.history_at, {{ var('history_max_age_minutes') }}),
    ('air_quality', l.air_at, {{ var('air_max_age_minutes') }})
) d(dataset, data_at, max_age_minutes)
