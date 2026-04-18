select
    order_month as month_start,
    count(*) as total_orders,
    round(sum(order_total), 2) as gross_revenue,
    round(sum(discount_amount), 2) as total_discount_amount,
    round(sum(net_order_total), 2) as net_revenue,
    round(avg(net_order_total), 2) as average_order_value,
    round(avg(discount_rate), 4) as discount_rate
from {{ ref('fct_orders') }}
group by order_month
