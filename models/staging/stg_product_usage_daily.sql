select usage_id, customer_id, usage_date, active_users, queries_executed, loaded_at
from {{ source('raw', 'product_usage_daily') }}
