with baseline as (
    select *,
        count(mean_temperature_c) filter (
            where complete_day and temperature_hours = expected_hours
        ) over recent_days as baseline_days,
        avg(mean_temperature_c) filter (
            where complete_day and temperature_hours = expected_hours
        ) over recent_days as baseline_temperature_c
    from {{ ref('int_weather_daily') }}
    window recent_days as (
        partition by location_id order by local_date::timestamp
        range between interval '30 days' preceding and interval '1 day' preceding
    )
),
difference as (
    select *,
        case when complete_day and temperature_hours = expected_hours and baseline_days >= 7
             then mean_temperature_c - baseline_temperature_c end as temperature_deviation_c
    from baseline
)
select location_id, local_date, mean_temperature_c, baseline_days,
    baseline_temperature_c, temperature_deviation_c,
    abs(temperature_deviation_c) >= 5.0 as is_temperature_anomaly
from difference
