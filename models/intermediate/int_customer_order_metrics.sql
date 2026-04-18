select
    customer_id,
    count(*) as total_orders,
    sum(order_total) as gross_revenue,
    sum(net_order_total) as net_revenue,
    sum(discount_amount) as total_discount_amount,
    max(order_date) as last_order_date
from {{ ref('fct_orders') }}
group by customer_id

