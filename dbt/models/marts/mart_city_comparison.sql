select
    d.*,
    r.mean_temperature_c as regional_mean_temperature_c,
    r.cities_available as regional_cities_available,
    case when d.complete_day and d.temperature_hours = d.hours_available
         then d.mean_temperature_c - r.mean_temperature_c end as temperature_vs_region_c,
    a.baseline_days, a.baseline_temperature_c, a.temperature_deviation_c,
    a.is_temperature_anomaly
from {{ ref('mart_daily_weather') }} d
left join {{ ref('mart_regional_weather') }} r using (local_date, region)
left join {{ ref('int_weather_anomalies') }} a using (local_date, location_id)
