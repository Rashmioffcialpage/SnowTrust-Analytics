select customer_id, customer_name, industry, region, created_date, loaded_at
from {{ source('raw', 'customers') }}
