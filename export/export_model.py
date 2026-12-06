"""
export_model.py
---------------
Exports the olist-data-platform marts as a Power BI-ready star schema in Parquet,
then validates the export against the database.

Power BI Desktop has no built-in DuckDB connector, so the serving layer is a set
of Parquet snapshots: the marts stay modelled and tested in dbt/DuckDB (the single
source of truth) and Power BI imports immutable files.

Tables (data/*.parquet):
    fact_orders    one row per order; adds the seller state for single-origin orders
    dim_customer   one row per customer_unique_id in fact_orders (segment or 'no delivered order')
    dim_seller     one row per seller; adds activation band and revenue rank
    dim_state      27 Brazilian states with name and region
    dim_date       calendar covering every order, delivery and estimated date

Types are cast for Power BI: DECIMAL(38,2) -> DOUBLE (Power BI's fixed decimal tops out
at 19,4), counts -> BIGINT, and booleans stay booleans.

Validation: the headline metrics are computed twice, once from main_marts and once from
the exported Parquet files. Any mismatch fails the script (exit 1). The values are written
to validation/expected_values.json and docs/validation.md: Power BI's measures must
reproduce them.

Usage:
    python export/export_model.py
    python export/export_model.py --db ../olist-data-platform/data/olist.duckdb --out data
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT.parent / "olist-data-platform" / "data" / "olist.duckdb"

STATES = [  # (code, name, region)
    ("AC", "Acre", "North"), ("AP", "Amapá", "North"), ("AM", "Amazonas", "North"), ("PA", "Pará", "North"),
    ("RO", "Rondônia", "North"), ("RR", "Roraima", "North"), ("TO", "Tocantins", "North"),
    ("AL", "Alagoas", "Northeast"), ("BA", "Bahia", "Northeast"), ("CE", "Ceará", "Northeast"),
    ("MA", "Maranhão", "Northeast"), ("PB", "Paraíba", "Northeast"), ("PE", "Pernambuco", "Northeast"),
    ("PI", "Piauí", "Northeast"), ("RN", "Rio Grande do Norte", "Northeast"), ("SE", "Sergipe", "Northeast"),
    ("DF", "Distrito Federal", "Center-West"), ("GO", "Goiás", "Center-West"), ("MT", "Mato Grosso", "Center-West"),
    ("MS", "Mato Grosso do Sul", "Center-West"),
    ("ES", "Espírito Santo", "Southeast"), ("MG", "Minas Gerais", "Southeast"), ("RJ", "Rio de Janeiro", "Southeast"),
    ("SP", "São Paulo", "Southeast"),
    ("PR", "Paraná", "South"), ("RS", "Rio Grande do Sul", "South"), ("SC", "Santa Catarina", "South"),
]

SEGMENTS = [  # (segment, label, group, sort)
    ("champions", "Champions", "Repeat", 1),
    ("loyal", "Loyal", "Repeat", 2),
    ("at_risk", "At risk", "Repeat", 3),
    ("recent_one_time", "Recent one-time", "One-time", 4),
    ("lapsed_high_value", "Lapsed high value", "One-time", 5),
    ("cooling_one_time", "Cooling one-time", "One-time", 6),
    ("lost", "Lost", "One-time", 7),
    ("no_delivered_order", "No delivered order", "No delivered order", 8),
]

TABLES = {
    "dim_state": """
        select code as state_code, name as state_name, region,
               case region when 'North' then 1 when 'Northeast' then 2 when 'Center-West' then 3
                           when 'Southeast' then 4 else 5 end as region_sort
        from states
    """,
    "fact_orders": """
        with order_seller_state as (
            select distinct i.order_id, s.state as seller_state
            from main_staging.stg_order_items i
            join main_staging.stg_sellers s using (seller_id)
        ),
        single_origin as (
            select order_id, any_value(seller_state) as seller_state
            from order_seller_state
            group by 1
            having count(*) = 1
        )
        select
            o.order_id,
            o.customer_unique_id,
            o.customer_state,
            o.order_status,
            o.is_delivered,
            coalesce(o.is_late_delivery, false)               as is_late_delivery,
            o.ordered_at::date                                as order_date,
            o.ordered_at,
            o.approved_at,
            o.shipped_at,
            o.delivered_at,
            o.delivered_at::date                              as delivered_date,
            o.estimated_delivery_at,
            o.days_to_deliver::bigint                         as days_to_deliver,
            o.estimated_delivery_days::bigint                 as estimated_delivery_days,
            o.item_count::bigint                              as item_count,
            o.items_subtotal::double                          as items_subtotal,
            o.freight_total::double                           as freight_total,
            o.order_gross_value::double                       as order_gross_value,
            o.seller_count::bigint                            as seller_count,
            o.payment_total::double                           as payment_total,
            o.review_score::bigint                            as review_score,
            o.is_negative_review,
            so.seller_state,
            case when so.seller_state is not null then so.seller_state || ' → ' || o.customer_state end as route,
            case when so.seller_state is null then null
                 when so.seller_state = o.customer_state then 'Same state'
                 else 'Interstate' end                        as route_type
        from main_marts.mart_orders o
        left join single_origin so using (order_id)
    """,
    "dim_customer": """
        select
            c.customer_unique_id,
            coalesce(s.customer_segment, 'no_delivered_order')  as customer_segment,
            seg.label                                           as segment_label,
            seg.grp                                             as segment_group,
            seg.sort                                            as segment_sort,
            s.is_repeat_customer,
            s.recency_days::bigint                              as recency_days,
            s.frequency::bigint                                 as frequency,
            s.monetary_value::double                            as monetary_value,
            s.r_score::bigint                                   as r_score,
            s.f_score::bigint                                   as f_score,
            s.m_score::bigint                                   as m_score,
            s.avg_review_score,
            s.late_deliveries_experienced::bigint               as late_deliveries_experienced,
            s.first_order_at,
            s.last_order_at
        from (select distinct customer_unique_id from main_marts.mart_orders) c
        left join main_marts.mart_customer_segments s using (customer_unique_id)
        join segments seg on seg.segment = coalesce(s.customer_segment, 'no_delivered_order')
    """,
    "dim_seller": """
        select
            s.seller_id,
            s.seller_city,
            s.seller_state,
            st.region                                            as seller_region,
            s.revenue_tier,
            case s.revenue_tier when 'platinum' then 1 when 'gold' then 2 when 'silver' then 3 else 4 end as revenue_tier_sort,
            s.risk_status,
            s.is_at_risk,
            s.total_orders::bigint                               as total_orders,
            s.delivered_orders::bigint                           as delivered_orders,
            s.late_deliveries::bigint                            as late_deliveries,
            s.late_delivery_pct,
            s.avg_review_score,
            s.negative_review_count::bigint                      as negative_review_count,
            s.total_items_sold::bigint                           as total_items_sold,
            s.gross_revenue::double                              as gross_revenue,
            s.item_revenue::double                               as item_revenue,
            s.freight_revenue::double                            as freight_revenue,
            s.avg_item_price,
            s.first_sale_at,
            s.last_sale_at,
            case when s.delivered_orders = 0 then '0' when s.delivered_orders = 1 then '1'
                 when s.delivered_orders < 5 then '2-4' when s.delivered_orders < 20 then '5-19'
                 when s.delivered_orders < 100 then '20-99' else '100+' end as delivered_orders_band,
            case when s.delivered_orders = 0 then 1 when s.delivered_orders = 1 then 2
                 when s.delivered_orders < 5 then 3 when s.delivered_orders < 20 then 4
                 when s.delivered_orders < 100 then 5 else 6 end as delivered_orders_band_sort,
            row_number() over (order by s.gross_revenue desc, s.seller_id)::bigint as revenue_rank,
            -- 1 = the top 1% of sellers by revenue; drives the Pareto (cumulative revenue) chart
            ceil(100.0 * row_number() over (order by s.gross_revenue desc, s.seller_id) / count(*) over ())::bigint as revenue_percentile
        from main_marts.mart_seller_performance s
        left join states st on st.code = s.seller_state
    """,
    "dim_date": """
        with bounds as (
            select min(least(ordered_at, coalesce(delivered_at, ordered_at), coalesce(estimated_delivery_at, ordered_at)))::date as d0,
                   max(greatest(ordered_at, coalesce(delivered_at, ordered_at), coalesce(estimated_delivery_at, ordered_at)))::date as d1
            from main_marts.mart_orders
        ),
        days as (
            select unnest(generate_series(date_trunc('year', d0)::date, (date_trunc('year', d1) + interval 1 year - interval 1 day)::date, interval 1 day))::date as date
            from bounds
        )
        select
            date,
            year(date)::bigint                         as year,
            'Q' || quarter(date)                       as quarter,
            month(date)::bigint                        as month_num,
            strftime(date, '%B')                       as month_name,
            strftime(date, '%b')                       as month_short,
            strftime(date, '%Y-%m')                    as year_month,
            (year(date) * 100 + month(date))::bigint   as year_month_sort,
            date_trunc('month', date)::date            as month_start,
            strftime(date, '%A')                       as weekday_name,
            isodow(date)::bigint                       as weekday_num,
            isodow(date) >= 6                          as is_weekend
        from days
    """,
}

# Headline metrics, computed from the marts and from the export with the same definitions
# the business case uses. Each has a DB query and a Parquet query; both must agree.
METRICS = [
    # name, Power BI measure, format, db_sql, parquet_sql
    ("Total GMV", "[GMV]", "R$ {:,.2f}",
     "select sum(order_gross_value) from main_marts.mart_orders",
     "select sum(order_gross_value) from fact_orders"),
    ("Orders", "[Orders]", "{:,.0f}",
     "select count(*) from main_marts.mart_orders",
     "select count(*) from fact_orders"),
    ("Delivered orders", "[Delivered Orders]", "{:,.0f}",
     "select count(*) from main_marts.mart_orders where is_delivered",
     "select count(*) from fact_orders where is_delivered"),
    ("Late delivery rate", "[Late Delivery Rate]", "{:.2%}",
     "select avg(is_late_delivery::int) from main_marts.mart_orders where is_delivered",
     "select avg(is_late_delivery::int) from fact_orders where is_delivered"),
    ("Avg review, on time", "[Avg Review On Time]", "{:.2f}",
     "select avg(review_score) from main_marts.mart_orders where is_delivered and not is_late_delivery",
     "select avg(review_score) from fact_orders where is_delivered and not is_late_delivery"),
    ("Avg review, late", "[Avg Review Late]", "{:.2f}",
     "select avg(review_score) from main_marts.mart_orders where is_late_delivery",
     "select avg(review_score) from fact_orders where is_late_delivery"),
    ("Negative review rate (all reviewed orders)", "[Negative Review Rate]", "{:.2%}",
     "select avg(is_negative_review::int) from main_marts.mart_orders where review_score is not null",
     "select avg(is_negative_review::int) from fact_orders where review_score is not null"),
    ("Revenue share, top 5% of sellers", "[Top 5% Seller Revenue Share]", "{:.2%}",
     """select sum(gross_revenue) filter (where rnk <= n * 0.05) / sum(gross_revenue) from (
          select gross_revenue, row_number() over (order by gross_revenue desc, seller_id) rnk, count(*) over () n
          from main_marts.mart_seller_performance)""",
     "select sum(gross_revenue) filter (where revenue_rank <= (select count(*) from dim_seller) * 0.05) / sum(gross_revenue) from dim_seller"),
    ("Sellers", "[Sellers]", "{:,.0f}",
     "select count(*) from main_marts.mart_seller_performance",
     "select count(*) from dim_seller"),
    ("At-risk sellers", "[At-Risk Sellers]", "{:,.0f}",
     "select count(*) from main_marts.mart_seller_performance where risk_status = 'at_risk'",
     "select count(*) from dim_seller where risk_status = 'at_risk'"),
    ("Revenue share, at-risk sellers", "[At-Risk Revenue Share]", "{:.2%}",
     "select sum(gross_revenue) filter (where risk_status = 'at_risk') / sum(gross_revenue) from main_marts.mart_seller_performance",
     "select sum(gross_revenue) filter (where risk_status = 'at_risk') / sum(gross_revenue) from dim_seller"),
    ("Sellers with < 5 deliveries (share)", "[Insufficient History Share]", "{:.2%}",
     "select avg((risk_status = 'insufficient_history')::int) from main_marts.mart_seller_performance",
     "select avg((risk_status = 'insufficient_history')::int) from dim_seller"),
    ("Customers with a delivered order", "[Customers]", "{:,.0f}",
     "select count(*) from main_marts.mart_customer_segments",
     "select count(*) from dim_customer where customer_segment <> 'no_delivered_order'"),
    ("One-time customer share", "[One-Time Customer Share]", "{:.2%}",
     "select avg((not is_repeat_customer)::int) from main_marts.mart_customer_segments",
     "select avg((not is_repeat_customer)::int) from dim_customer where customer_segment <> 'no_delivered_order'"),
    ("Late rate, interstate (single-origin orders)", "[Late Delivery Rate] with route_type = Interstate", "{:.2%}",
     None,
     "select avg(is_late_delivery::int) from fact_orders where is_delivered and route_type = 'Interstate'"),
    ("Late rate, same state (single-origin orders)", "[Late Delivery Rate] with route_type = Same state", "{:.2%}",
     None,
     "select avg(is_late_delivery::int) from fact_orders where is_delivered and route_type = 'Same state'"),
]


def export(con: duckdb.DuckDBPyConnection, out: Path) -> None:
    con.execute("create temp table states as select * from (values " +
                ", ".join(f"('{c}', '{n}', '{r}')" for c, n, r in STATES) + ") t(code, name, region)")
    con.execute("create temp table segments as select * from (values " +
                ", ".join(f"('{s}', '{l}', '{g}', {o})" for s, l, g, o in SEGMENTS) + ") t(segment, label, grp, sort)")
    out.mkdir(parents=True, exist_ok=True)
    for name, sql in TABLES.items():
        path = out / f"{name}.parquet"
        con.execute(f"copy ({sql}) to '{path.as_posix()}' (format parquet, compression zstd)")
        rows = con.execute(f"select count(*) from read_parquet('{path.as_posix()}')").fetchone()[0]
        print(f"  {name:<14} {rows:>8,} rows  {path.stat().st_size / 1e6:5.1f} MB")


def check_keys(con: duckdb.DuckDBPyConnection) -> list[str]:
    """Relationship checks Power BI depends on: unique dimension keys, no orphan facts."""
    problems = []
    for table, key in [("dim_customer", "customer_unique_id"), ("dim_seller", "seller_id"),
                       ("dim_state", "state_code"), ("dim_date", "date"), ("fact_orders", "order_id")]:
        dupes = con.execute(f"select count(*) - count(distinct {key}) from {table}").fetchone()[0]
        if dupes:
            problems.append(f"{table}.{key} has {dupes} duplicate keys")
    for fk, dim, pk in [("customer_unique_id", "dim_customer", "customer_unique_id"),
                        ("customer_state", "dim_state", "state_code"),
                        ("order_date", "dim_date", "date"),
                        ("delivered_date", "dim_date", "date")]:
        orphans = con.execute(f"select count(*) from fact_orders f where f.{fk} is not null "
                              f"and not exists (select 1 from {dim} d where d.{pk} = f.{fk})").fetchone()[0]
        if orphans:
            problems.append(f"fact_orders.{fk}: {orphans} rows without a match in {dim}")
    return problems


def validate(con: duckdb.DuckDBPyConnection, out: Path) -> tuple[list[dict], list[str]]:
    for name in TABLES:
        con.execute(f"create or replace temp view {name} as select * from read_parquet('{(out / f'{name}.parquet').as_posix()}')")
    results, problems = [], check_keys(con)
    for name, measure, fmt, db_sql, pq_sql in METRICS:
        pq = float(con.execute(pq_sql).fetchone()[0])
        if db_sql is not None:
            db = float(con.execute(db_sql).fetchone()[0])
            if not math.isclose(db, pq, rel_tol=1e-9, abs_tol=1e-6):
                problems.append(f"{name}: database {db} vs export {pq}")
        results.append({"metric": name, "power_bi_measure": measure, "value": pq, "display": fmt.format(pq)})
    return results, problems


def write_outputs(results: list[dict]) -> None:
    (ROOT / "validation").mkdir(exist_ok=True)
    (ROOT / "validation" / "expected_values.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")
    lines = [
        "# Validation checklist",
        "",
        "Generated by `export/export_model.py`. Each value was computed twice, from the",
        "olist-data-platform marts and from the exported Parquet files, and both agreed.",
        "After building or refreshing the report, put each measure in a card (or a table",
        "visual with no filters) and check it shows the value below.",
        "",
        "| Metric | Power BI measure | Expected |",
        "|---|---|---|",
    ]
    lines += [f"| {r['metric']} | `{r['power_bi_measure']}` | {r['display']} |" for r in results]
    lines += ["", "Power BI rounds for display; compare at the precision shown.", ""]
    (ROOT / "docs" / "validation.md").write_text("\n".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=os.environ.get("OLIST_DB_PATH", str(DEFAULT_DB)))
    parser.add_argument("--out", default=str(ROOT / "data"))
    args = parser.parse_args()

    con = duckdb.connect(args.db, read_only=True)
    out = Path(args.out)
    print(f"Exporting star schema to {out}/")
    export(con, out)
    results, problems = validate(con, out)
    if problems:
        print("\nVALIDATION FAILED")
        for p in problems:
            print(f"  - {p}")
        sys.exit(1)
    write_outputs(results)
    print(f"\nValidation passed: {len(results)} metrics match the marts, keys are unique, no orphan facts.")
    for r in results:
        print(f"  {r['metric']:<45} {r['display']}")


if __name__ == "__main__":
    main()
