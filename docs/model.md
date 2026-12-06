# Data model

A star schema around one order-grain fact table, plus a seller-grain table that stands alone.

```mermaid
erDiagram
    dim_date ||--o{ fact_orders : "order_date (active)"
    dim_date ||--o{ fact_orders : "delivered_date (inactive)"
    dim_state ||--o{ fact_orders : "customer_state"
    dim_customer ||--o{ fact_orders : "customer_unique_id"
    dim_seller {
        string seller_id PK
        string revenue_tier
        string risk_status
        string delivered_orders_band
        int revenue_rank
        int revenue_percentile
    }
    fact_orders {
        string order_id PK
        date order_date FK
        date delivered_date FK
        string customer_state FK
        string customer_unique_id FK
        number order_gross_value
        bool is_late_delivery
        int review_score
        string route_type
    }
    dim_customer {
        string customer_unique_id PK
        string customer_segment
        string segment_group
        number monetary_value
    }
    dim_state {
        string state_code PK
        string state_name
        string region
    }
    dim_date {
        date date PK
        int year
        string year_month
        date month_start
    }
```

| Table | Grain | Rows | Source |
|---|---|---|---|
| `fact_orders` | order | 99,441 | `mart_orders`, plus the seller state for orders whose sellers are all in one state |
| `dim_customer` | customer (`customer_unique_id`) | 96,096 | every customer in `fact_orders`, with `mart_customer_segments` (93,358 have a delivered order; the rest are `no_delivered_order`) |
| `dim_seller` | seller | 3,095 | `mart_seller_performance`, plus activation band, revenue rank and percentile |
| `dim_state` | state | 27 | static list: name and region |
| `dim_date` | day | 1,096 | calendar for 2016–2018 |

## Design choices

- **`dim_seller` has no relationship.** An order can have several sellers, and the marts keep seller metrics
  (revenue, late rate, risk status) at seller grain. Linking it to orders would need an order-item bridge
  and bidirectional filtering, which adds ambiguity for no gain on these pages. Seller visuals slice
  `dim_seller` by its own columns.
- **Two date roles.** Orders relate to the calendar by order date (active) and delivery date (inactive,
  used with `USERELATIONSHIP` in `Delivered Orders by Delivery Date`).
- **Customers without a delivered order are kept** as `no_delivered_order`, so every order has a customer
  row (no blank member). The customer measures exclude them, matching the mart.
- **Derived columns are computed in the export, not in DAX:** route, activation band, revenue rank, sort
  keys. They come from tested SQL and keep the model lean.
- **Money is fixed decimal (Currency) in Power Query,** so sums are exact to the cent.
