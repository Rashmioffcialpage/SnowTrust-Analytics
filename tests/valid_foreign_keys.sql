
select 'opportunities.customer_id' as relationship, o.customer_id as invalid_id
from {{ ref('stg_opportunities') }} o
left join {{ ref('stg_customers') }} c on o.customer_id = c.customer_id
where c.customer_id is null

union all

select 'subscriptions.customer_id', s.customer_id
from {{ ref('stg_subscriptions') }} s
left join {{ ref('stg_customers') }} c on s.customer_id = c.customer_id
where c.customer_id is null

union all

select 'product_usage_daily.customer_id', u.customer_id
from {{ ref('stg_product_usage_daily') }} u
left join {{ ref('stg_customers') }} c on u.customer_id = c.customer_id
where c.customer_id is null

union all

select 'invoices.subscription_id', i.subscription_id
from {{ ref('stg_invoices') }} i
left join {{ ref('stg_subscriptions') }} s
    on i.subscription_id = s.subscription_id
where s.subscription_id is null
