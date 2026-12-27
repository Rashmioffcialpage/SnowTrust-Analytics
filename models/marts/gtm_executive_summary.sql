{{ config(schema='ANALYTICS', materialized='table') }}

{% set as_of = var('as_of_date', '2026-12-27') %}

with subscriptions as (
    select
        count(distinct customer_id) as active_customers,
        coalesce(sum(monthly_recurring_revenue_usd), 0) as mrr_usd
    from {{ ref('stg_subscriptions') }}
    where start_date <= to_date('{{ as_of }}')
      and (
          end_date is null
          or end_date > to_date('{{ as_of }}')
      )
),

opportunities as (
    select
        coalesce(sum(
            case when stage in ('Qualified', 'Proposal')
                 then annual_contract_value_usd else 0 end
        ), 0) as open_pipeline_acv_usd,
        coalesce(count_if(stage = 'Closed Won'), 0) as won_count,
        coalesce(count_if(
            stage in ('Closed Won', 'Closed Lost')
        ), 0) as closed_count
    from {{ ref('stg_opportunities') }}
    where created_date <= to_date('{{ as_of }}')
),

invoices as (
    select
        coalesce(sum(invoice_amount_usd), 0) as invoiced_usd,
        coalesce(sum(
            case when payment_status = 'Pending'
                 then invoice_amount_usd else 0 end
        ), 0) as pending_invoice_usd
    from {{ ref('stg_invoices') }}
    where invoice_date <= to_date('{{ as_of }}')
)

select
    to_date('{{ as_of }}') as as_of_date,
    s.active_customers,
    s.mrr_usd,
    s.mrr_usd * 12 as annualized_mrr_usd,
    o.open_pipeline_acv_usd,
    o.won_count,
    o.closed_count,
    round(
        100.0 * o.won_count / nullif(o.closed_count, 0), 2
    ) as closed_opportunity_win_rate_pct,
    i.invoiced_usd,
    i.pending_invoice_usd,
    current_timestamp() as built_at
from subscriptions s
cross join opportunities o
cross join invoices i
