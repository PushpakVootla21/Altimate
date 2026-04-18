select
    order_id,
    customer_id,
    order_date,
    order_month,
    order_total,
    discount_amount,
    net_order_total,
    status,
    has_discount,
    revenue_band,
    case
        when order_total = 0 then 0
        else round(discount_amount / order_total, 4)
    end as discount_rate
from {{ ref('int_orders_typed') }}

