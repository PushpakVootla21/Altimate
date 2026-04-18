select
    customer_id,
    customer_name,
    total_orders,
    round(net_revenue, 2) as lifetime_net_revenue,
    case
        when total_orders = 0 then 0
        else round(net_revenue / total_orders, 2)
    end as average_order_value,
    customer_health
from {{ ref('dim_customers') }}

