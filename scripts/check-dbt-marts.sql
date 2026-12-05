-- Compare the analytics views with raw warehouse data in a consistent snapshot.
\set ON_ERROR_STOP on
begin isolation level repeatable read;

create temporary table expected_city on commit drop as
select
    l.location_id, l.region, (w.valid_at at time zone l.timezone)::date as local_date,
    count(*) as hours_available,
    count(w.readings ->> 'temperature_2m') as temperature_hours,
    min((w.readings ->> 'temperature_2m')::numeric) as min_temperature_c,
    avg((w.readings ->> 'temperature_2m')::numeric) as mean_temperature_c,
    max((w.readings ->> 'temperature_2m')::numeric) as max_temperature_c
from raw.weather_history w
join raw.dim_location l using (location_id)
where w.source = 'https://archive-api.open-meteo.com/v1/archive'
    and w.model = 'era5' and w.interval_seconds = 3600
    and (w.valid_at at time zone l.timezone)::date between '2026-11-25' and '2026-11-27'
group by 1, 2, 3;

-- This November period has 24-hour days in metropolitan France.
create temporary table expected_region on commit drop as
select local_date, region, count(*) as cities_available,
    avg(mean_temperature_c) as mean_temperature_c,
    min(min_temperature_c) as min_temperature_c,
    max(max_temperature_c) as max_temperature_c
from expected_city
where hours_available = 24 and temperature_hours = 24
group by local_date, region;

create temporary table expected_extreme on commit drop as
with bounds as (
    select local_date, region,
        min(min_temperature_c) as coldest, max(max_temperature_c) as hottest,
        case when grouping(region) = 1 then 'national' else 'regional' end as scope
    from expected_city
    where hours_available = 24 and temperature_hours = 24
    group by grouping sets ((local_date), (local_date, region))
)
select b.local_date, b.scope, b.region, 'coldest' as extreme, c.location_id,
    b.coldest::double precision as temperature_c
from bounds b
join expected_city c on c.local_date = b.local_date and c.min_temperature_c = b.coldest
    and (b.scope = 'national' or c.region = b.region)
where c.hours_available = 24 and c.temperature_hours = 24
union all
select b.local_date, b.scope, b.region, 'hottest', c.location_id, b.hottest::double precision
from bounds b
join expected_city c on c.local_date = b.local_date and c.max_temperature_c = b.hottest
    and (b.scope = 'national' or c.region = b.region)
where c.hours_available = 24 and c.temperature_hours = 24;

do $$
begin
    if (select count(*) from expected_city where local_date = '2026-11-25') < 20
        or (select count(*) from expected_region where local_date = '2026-11-25') < 13 then
        raise exception 'Missing reference period data for 2026-11-25';
    end if;

    if exists (
        select 1 from expected_city e
        full join (
            select * from analytics.mart_daily_weather
            where local_date between '2026-11-25' and '2026-11-27'
        ) m using (location_id, local_date)
        where e.location_id is null or m.location_id is null
            or (m.region, m.hours_available, m.temperature_hours, m.complete_day,
                m.min_temperature_c, round(m.mean_temperature_c::numeric, 6), m.max_temperature_c)
            is distinct from
               (e.region, e.hours_available, e.temperature_hours, e.hours_available = 24,
                e.min_temperature_c, round(e.mean_temperature_c, 6), e.max_temperature_c)
    ) then raise exception 'Daily weather differs from raw ERA5 values'; end if;

    if exists (
        select 1 from expected_region e
        full join (
            select * from analytics.mart_regional_weather
            where local_date between '2026-11-25' and '2026-11-27'
        ) m using (local_date, region)
        where e.region is null or m.region is null
            or (m.cities_available, m.min_temperature_c, round(m.mean_temperature_c::numeric, 6),
                m.max_temperature_c) is distinct from
               (e.cities_available, e.min_temperature_c, round(e.mean_temperature_c, 6),
                e.max_temperature_c)
    ) then raise exception 'Regional weather differs from raw ERA5 city means'; end if;

    if exists (
        with expected_comparison as (
            select c.location_id, c.local_date, r.cities_available,
                r.mean_temperature_c as regional_mean,
                case when c.temperature_hours = 24 and c.hours_available = 24
                     then c.mean_temperature_c - r.mean_temperature_c end as departure
            from expected_city c
            left join expected_region r using (local_date, region)
        )
        select 1 from expected_comparison e
        full join (
            select * from analytics.mart_city_comparison
            where local_date between '2026-11-25' and '2026-11-27'
        ) m using (location_id, local_date)
        where e.location_id is null or m.location_id is null
            or (m.regional_cities_available,
                round(m.regional_mean_temperature_c::numeric, 6),
                round(m.temperature_vs_region_c::numeric, 6)) is distinct from
               (e.cities_available, round(e.regional_mean, 6), round(e.departure, 6))
    ) then raise exception 'City comparison differs from raw ERA5 regional reference'; end if;

    if exists (
        with actual as (
            select local_date, scope, region, extreme, location_id, temperature_c
            from analytics.mart_weather_extremes
            where local_date between '2026-11-25' and '2026-11-27'
        )
        (select * from expected_extreme except all select * from actual)
        union all
        (select * from actual except all select * from expected_extreme)
    ) then raise exception 'Weather extremes differ from raw ERA5 extremes'; end if;

    if exists (
        with expected_current as (
            select distinct on (l.location_id)
                l.location_id, w.valid_at, w.retrieved_at, w.source,
                (w.readings ->> 'temperature_2m')::double precision as temperature_c
            from raw.dim_location l left join raw.weather_current w using (location_id)
            where l.active
            order by l.location_id, w.valid_at desc, w.retrieved_at desc, w.source
        )
        select 1 from expected_current e
        full join analytics.mart_current_weather m using (location_id)
        where e.location_id is null or m.location_id is null
            or (m.valid_at, m.retrieved_at, m.source, m.temperature_c)
                is distinct from (e.valid_at, e.retrieved_at, e.source, e.temperature_c)
    ) then raise exception 'Current weather differs from latest raw samples'; end if;

    if not exists (select 1 from analytics.mart_weather_forecast) or exists (
        with expected_latest as (
            select max(snapshot_id) as snapshot_id from raw.forecast_snapshot group by location_id, source
        ), expected_points as (
            select f.snapshot_id, f.valid_at, null::date as local_date,
                (f.readings ->> 'temperature_2m')::double precision as temperature_c,
                null::double precision as max_temperature_c
            from raw.forecast_hourly f join expected_latest using (snapshot_id)
            union all
            select f.snapshot_id, null, f.local_date, null,
                (f.readings ->> 'temperature_2m_max')::double precision
            from raw.forecast_daily f join expected_latest using (snapshot_id)
        ), actual as (
            select snapshot_id, valid_at, local_date, temperature_c, max_temperature_c
            from analytics.mart_weather_forecast
        )
        (select * from expected_points except all select * from actual)
        union all
        (select * from actual except all select * from expected_points)
    ) then raise exception 'Forecast differs from latest raw snapshot points'; end if;

    if not exists (select 1 from analytics.mart_air_quality) or exists (
        with expected_air as (
            select location_id, source, domain, valid_at, retrieved_at,
                (readings ->> 'european_aqi')::double precision as european_aqi,
                (readings ->> 'pm2_5')::double precision as pm2_5_ug_m3
            from raw.air_quality where domain = 'cams_europe'
        ), actual as (
            select location_id, source, domain, valid_at, retrieved_at, european_aqi, pm2_5_ug_m3
            from analytics.mart_air_quality
        )
        (select * from expected_air except all select * from actual)
        union all
        (select * from actual except all select * from expected_air)
    ) then raise exception 'Air quality differs from raw CAMS Europe values'; end if;
end $$;

select local_date, count(*) as regions, sum(cities_available) as complete_cities
from expected_region group by local_date order by local_date;

set local role weather_reader;
select
    (select count(*) from analytics.mart_current_weather) as current_cities,
    (select count(*) from analytics.mart_daily_weather) as daily_rows,
    (select count(*) from analytics.mart_city_comparison) as comparison_rows,
    (select count(*) from analytics.mart_regional_weather) as region_rows,
    (select count(*) from analytics.mart_weather_extremes) as extreme_rows,
    (select count(*) from analytics.mart_weather_forecast) as forecast_points,
    (select count(*) from analytics.mart_air_quality) as air_points;
rollback;
