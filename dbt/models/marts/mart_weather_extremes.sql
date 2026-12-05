with complete_temperatures as (
    select
        local_date, location_id, city, region, min_temperature_c, max_temperature_c,
        min(min_temperature_c) over national_day as national_min_temperature_c,
        max(max_temperature_c) over national_day as national_max_temperature_c,
        min(min_temperature_c) over regional_day as regional_min_temperature_c,
        max(max_temperature_c) over regional_day as regional_max_temperature_c
    from {{ ref('mart_daily_weather') }}
    where complete_day and temperature_hours = hours_available
    window national_day as (partition by local_date),
           regional_day as (partition by local_date, region)
)
select
    d.local_date, e.scope, e.region, e.extreme,
    d.location_id, d.city, e.temperature_c
from complete_temperatures d
cross join lateral (
    values
        ('national', null::text, 'coldest', d.min_temperature_c, d.national_min_temperature_c),
        ('national', null::text, 'hottest', d.max_temperature_c, d.national_max_temperature_c),
        ('regional', d.region, 'coldest', d.min_temperature_c, d.regional_min_temperature_c),
        ('regional', d.region, 'hottest', d.max_temperature_c, d.regional_max_temperature_c)
) e(scope, region, extreme, temperature_c, extreme_temperature_c)
where e.temperature_c = e.extreme_temperature_c
