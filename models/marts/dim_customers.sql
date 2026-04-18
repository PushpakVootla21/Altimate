select
    profile.customer_id,
    profile.customer_name,
    profile.email,
    profile.signup_date,
    profile.signup_month,
    profile.region,
    coalesce(metrics.total_orders, 0) as total_orders,
    coalesce(metrics.gross_revenue, 0) as gross_revenue,
    coalesce(metrics.net_revenue, 0) as net_revenue,
    coalesce(metrics.total_discount_amount, 0) as total_discount_amount,
    metrics.last_order_date,
    case
        when metrics.last_order_date is null then 'new'
        when metrics.last_order_date >= date '2024-04-01' then 'active'
        else 'at_risk'
    end as customer_health
from {{ ref('int_customer_profile') }} as profile
left join {{ ref('int_customer_order_metrics') }} as metrics
    on profile.customer_id = metrics.customer_id
