// Query: dim_customer
// Home > Transform data > New Source > Blank Query, rename it to dim_customer,
// then View > Advanced Editor and replace everything with the code below.
let
    Source = Parquet.Document(File.Contents(DataFolder & "dim_customer.parquet")),
    Typed = Table.TransformColumnTypes(Source, {{"monetary_value", Currency.Type}, {"recency_days", Int64.Type}, {"frequency", Int64.Type}, {"r_score", Int64.Type}, {"f_score", Int64.Type}, {"m_score", Int64.Type}, {"segment_sort", Int64.Type}, {"avg_review_score", type number}, {"late_deliveries_experienced", Int64.Type}, {"first_order_at", type datetime}, {"last_order_at", type datetime}, {"is_repeat_customer", type logical}})
in
    Typed
