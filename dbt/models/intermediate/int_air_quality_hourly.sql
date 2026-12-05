select a.*, l.timezone, (a.valid_at at time zone l.timezone)::date as local_date
from {{ ref('stg_air_quality') }} a
join {{ ref('stg_locations') }} l using (location_id)
where a.domain = 'cams_europe'
