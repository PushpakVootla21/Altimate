select
    cast(order_id as integer) as order_id,
    cast(customer_id as integer) as customer_id,
    cast(order_date as date) as order_date,
    cast(order_total as double) as order_total,
    cast(discount_amount as double) as discount_amount,
    cast(order_total as double) - cast(discount_amount as double) as net_order_total,
    trim(status) as status
from {{ ref('orders') }}

