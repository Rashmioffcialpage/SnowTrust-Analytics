-- Expected results for the original five-customer demo fixture.
-- Update this fixture test when deliberately changing the sample dataset.
select *
from {{ ref('gtm_executive_summary') }}
where active_customers != 3
   or mrr_usd != 9500
   or open_pipeline_acv_usd != 90000
   or won_count != 3
   or closed_count != 5
   or closed_opportunity_win_rate_pct != 60
   or invoiced_usd != 9500
   or pending_invoice_usd != 1500

union all

select *
from {{ ref('gtm_executive_summary') }}
qualify count(*) over () != 1
