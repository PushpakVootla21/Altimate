select
    cast(payment_id as integer) as payment_id,
    cast(order_id as integer) as order_id,
    trim(payment_method) as payment_method,
    trim(payment_status) as payment_status,
    cast(amount_paid as double) as amount_paid
from {{ ref('payments') }}

