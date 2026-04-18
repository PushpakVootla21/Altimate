select
    cast(customer_id as integer) as customer_id,
    trim(customer_name) as customer_name,
    lower(trim(email)) as email,
    cast(signup_date as date) as signup_date,
    trim(region) as region
from {{ ref('customers') }}

