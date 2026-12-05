{{ config(enabled=var('validate_live_data', false), tags=['live_freshness']) }}

select location_id, dataset, status
from {{ ref('mart_data_freshness') }}
where status <> 'fresh'
union all
select null as location_id, 'all' as dataset, 'missing' as status
where not exists (select 1 from {{ ref('mart_data_freshness') }})
