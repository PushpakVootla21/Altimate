select
    priced.order_id,
    priced.customer_id,
    priced.order_date,
    priced.order_month,
    priced.order_total,
    priced.discount_amount,
    priced.discount_rate,
    priced.net_order_total,
    priced.status,
    priced.revenue_band,
    payments.amount_paid_total,
    payments.latest_payment_status,
    priced.net_order_total - coalesce(payments.amount_paid_total, 0) as payment_gap,
    case
        when coalesce(payments.amount_paid_total, 0) >= priced.net_order_total then true
        else false
    end as is_paid_in_full
from {{ ref('int_orders_priced') }} as priced
left join {{ ref('int_order_payment_summary') }} as payments
    on priced.order_id = payments.order_id

