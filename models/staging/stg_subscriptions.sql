select subscription_id, customer_id, start_date, end_date, monthly_recurring_revenue_usd, loaded_at
from {{ source('raw', 'subscriptions') }}
