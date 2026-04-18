select
    customer_id,
    customer_name,
    email,
    signup_date,
    date_trunc('month', signup_date) as signup_month,
    region
from {{ ref('stg_customers') }}

