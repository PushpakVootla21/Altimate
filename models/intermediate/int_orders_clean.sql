select
    order_id,
    customer_id,
    order_date,
    order_total,
    discount_amount,
    net_order_total,
    status,
    case
        when discount_amount > 0 then true
        else false
    end as has_discount
from {{ ref('stg_orders') }}

