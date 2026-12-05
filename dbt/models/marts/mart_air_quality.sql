select
    a.*, l.city, l.region,
    case
        when a.european_aqi is null or a.european_aqi < 0 then null
        when a.european_aqi <= 20 then 'good'
        when a.european_aqi <= 40 then 'fair'
        when a.european_aqi <= 60 then 'moderate'
        when a.european_aqi <= 80 then 'poor'
        when a.european_aqi <= 100 then 'very_poor'
        else 'extremely_poor'
    end as european_aqi_category
from {{ ref('int_air_quality_hourly') }} a
join {{ ref('stg_locations') }} l using (location_id)
