{{ config(schema='ANALYTICS', materialized='table') }}

select
    stage,
    count(*) as opportunity_count,
    sum(annual_contract_value_usd) as annual_contract_value_usd
from {{ ref('stg_opportunities') }}
where created_date <= to_date(
    '{{ var("as_of_date", "2026-12-27") }}'
)
group by stage
