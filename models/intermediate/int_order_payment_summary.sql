select
    order_id,
    sum(amount_paid) as amount_paid_total,
    max(payment_status) as latest_payment_status
from {{ ref('stg_payments') }}
group by order_id

