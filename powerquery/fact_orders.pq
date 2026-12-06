// Query: fact_orders
// Home > Transform data > New Source > Blank Query, rename it to fact_orders,
// then View > Advanced Editor and replace everything with the code below.
let
    Source = Parquet.Document(File.Contents(DataFolder & "fact_orders.parquet")),
    Typed = Table.TransformColumnTypes(Source, {{"order_date", type date}, {"delivered_date", type date}, {"ordered_at", type datetime}, {"approved_at", type datetime}, {"shipped_at", type datetime}, {"delivered_at", type datetime}, {"estimated_delivery_at", type datetime}, {"order_gross_value", Currency.Type}, {"items_subtotal", Currency.Type}, {"freight_total", Currency.Type}, {"payment_total", Currency.Type}, {"days_to_deliver", Int64.Type}, {"estimated_delivery_days", Int64.Type}, {"item_count", Int64.Type}, {"seller_count", Int64.Type}, {"review_score", Int64.Type}, {"is_delivered", type logical}, {"is_late_delivery", type logical}, {"is_negative_review", type logical}})
in
    Typed
