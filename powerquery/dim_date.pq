// Query: dim_date
// Home > Transform data > New Source > Blank Query, rename it to dim_date,
// then View > Advanced Editor and replace everything with the code below.
let
    Source = Parquet.Document(File.Contents(DataFolder & "dim_date.parquet")),
    Typed = Table.TransformColumnTypes(Source, {{"date", type date}, {"month_start", type date}, {"year", Int64.Type}, {"month_num", Int64.Type}, {"year_month_sort", Int64.Type}, {"weekday_num", Int64.Type}, {"is_weekend", type logical}})
in
    Typed
