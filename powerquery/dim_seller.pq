// Query: dim_seller
// Home > Transform data > New Source > Blank Query, rename it to dim_seller,
// then View > Advanced Editor and replace everything with the code below.
let
    Source = Parquet.Document(File.Contents(DataFolder & "dim_seller.parquet")),
    Typed = Table.TransformColumnTypes(Source, {{"gross_revenue", Currency.Type}, {"item_revenue", Currency.Type}, {"freight_revenue", Currency.Type}, {"total_orders", Int64.Type}, {"delivered_orders", Int64.Type}, {"late_deliveries", Int64.Type}, {"late_delivery_pct", type number}, {"avg_review_score", type number}, {"revenue_rank", Int64.Type}, {"revenue_percentile", Int64.Type}, {"revenue_tier_sort", Int64.Type}, {"delivered_orders_band_sort", Int64.Type}, {"first_sale_at", type datetime}, {"last_sale_at", type datetime}, {"is_at_risk", type logical}})
in
    Typed
