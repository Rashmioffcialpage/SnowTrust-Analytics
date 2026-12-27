select invoice_id, subscription_id, invoice_date, invoice_amount_usd, payment_status, loaded_at
from {{ source('raw', 'invoices') }}
