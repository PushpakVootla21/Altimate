select
    order_id,
    customer_id,
    order_date,
    date_trunc('month', order_date) as order_month,
    order_total,
    discount_amount,
    net_order_total,
    status,
    has_discount,
    case
        when order_total >= 150 then 'enterprise'
        when order_total >= 75 then 'growth'
        else 'starter'
    end as revenue_band
from {{ ref('int_orders_clean') }}

