// Query: dim_state
// Home > Transform data > New Source > Blank Query, rename it to dim_state,
// then View > Advanced Editor and replace everything with the code below.
let
    Source = Parquet.Document(File.Contents(DataFolder & "dim_state.parquet")),
    Typed = Table.TransformColumnTypes(Source, {{"region_sort", Int64.Type}})
in
    Typed
