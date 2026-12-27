select opportunity_id, customer_id, stage, annual_contract_value_usd, created_date, close_date, acquisition_channel, loaded_at
from {{ source('raw', 'opportunities') }}
