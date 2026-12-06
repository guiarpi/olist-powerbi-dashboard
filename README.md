**Part 5 of 6 in the [Olist data portfolio](https://guiarpi.github.io/olist-portfolio/)** · [Platform](https://github.com/guiarpi/olist-data-platform) → [Governance](https://github.com/guiarpi/olist-data-governance) → [Business case](https://github.com/guiarpi/olist-business-case) → [Product analytics](https://github.com/guiarpi/olist-product-analytics) → **Power BI** → [Overview](https://guiarpi.github.io/olist-portfolio/)

# olist-powerbi-dashboard

A Power BI report on the Olist marketplace marts built by
[olist-data-platform](https://github.com/guiarpi/olist-data-platform). It covers revenue, seller activation and
risk, delivery reliability and reviews, and customer segments. The model is a star schema fed by a validated
Parquet export, with measures written in DAX.

> **Status: in progress.** The export, model design, measures and build guide are done. The report itself is
> being built in Power BI Desktop; screenshots and the `.pbix` will follow.

## How it works

```
olist-data-platform (dbt + DuckDB marts)
        │  export/export_model.py   star schema → data/*.parquet, validated against the marts
        ▼
Power Query (one DataFolder parameter, powerquery/*.pq)
        ▼
Model: fact_orders + dim_date, dim_state, dim_customer; dim_seller standalone   (docs/model.md)
        ▼
DAX measures (dax/measures.dax) → 4 report pages
```

**Why Parquet and not a live connection?** Power BI Desktop has no built-in DuckDB connector. An ODBC driver
works, but it ties the report to one machine's driver setup and DuckDB file path. Instead, the marts stay
modelled and tested in dbt, and Power BI imports immutable Parquet snapshots through one folder parameter.
The export is the serving layer, and it checks itself.

## Validation

`export/export_model.py` computes 16 headline metrics twice, once from the marts and once from the exported
files, and fails if any differ. It also checks that dimension keys are unique and that every order matches a
customer, state and date. The values become the checklist in [docs/validation.md](docs/validation.md); the
report's measures must reproduce them before any page is built. A few of them:

| Metric | Expected |
|---|---|
| GMV | R$ 15,843,553.24 |
| Late delivery rate | 6.77% |
| Avg review, on time vs late | 4.29 vs 2.27 |
| Revenue share, top 5% of sellers | 52.39% |
| Sellers with < 5 deliveries | 42.94% |
| One-time customers | 97.00% |

These match [olist-business-case](https://github.com/guiarpi/olist-business-case) and the
[landing page](https://guiarpi.github.io/olist-portfolio/), because they all come from the same marts.

## Report pages

| Page | Question | Main visuals |
|---|---|---|
| Overview | How is the marketplace doing? | KPI cards, monthly GMV, delivered orders vs late rate, late rate by region |
| Sellers | Who drives revenue, and who never gets going? | Activation bands (share of sellers vs revenue), revenue Pareto, risk status, top sellers |
| Delivery & reviews | Where does delivery break, and what does it cost? | Late rate by state vs national, seller-state × region heatmap, negative reviews on time vs late |
| Customers | Who buys, and who comes back? | Segments (repeat vs one-time), share of customers vs spend |

## Repo layout

```
olist-powerbi-dashboard/
├── export/export_model.py     # marts → star schema Parquet + validation
├── powerquery/*.pq            # M code for the DataFolder parameter and each table
├── dax/measures.dax           # every measure, with format and display folder
├── theme/olist-theme.json     # report theme (portfolio palette)
├── docs/
│   ├── build_guide.md         # step-by-step build in Power BI Desktop
│   ├── model.md               # star schema and design choices
│   └── validation.md          # generated: values the measures must reproduce
├── validation/expected_values.json
└── data/                      # generated Parquet (not committed)
```

## Run the export

Requires a built [olist-data-platform](https://github.com/guiarpi/olist-data-platform) checkout; by default
the script looks for it next to this repo. Set `OLIST_DB_PATH` or pass `--db` to point elsewhere.

```bash
pip install -r requirements.txt
python export/export_model.py
```

Then follow [docs/build_guide.md](docs/build_guide.md).

## Roadmap

- Commit the report as a Power BI project (`.pbip`, TMDL), so model and measure changes diff in git
- Drillthrough page from a state to its worst routes and sellers
- Row-level security demo: a regional manager sees only their region
- Publish to Power BI Service with scheduled refresh (needs a Pro or Fabric workspace)

## Olist portfolio

| Part | Repo | What it is |
|---|---|---|
| 1 | [olist-data-platform](https://github.com/guiarpi/olist-data-platform) | ELT pipeline and dbt project (DuckDB) that builds the marts |
| 2 | [olist-data-governance](https://github.com/guiarpi/olist-data-governance) | Data contracts enforced in CI, generated dictionary, quality scorecard, LGPD privacy notes |
| 3 | [olist-business-case](https://github.com/guiarpi/olist-business-case) | Seller growth case study: SQL, deck, executive summary, [live dashboard](https://guiarpi.github.io/olist-business-case/deck/dashboard.html) |
| 4 | [olist-product-analytics](https://github.com/guiarpi/olist-product-analytics) | Segmentation, engagement, A/B test design, regional delivery |
| 5 | **olist-powerbi-dashboard** (this repo) | Power BI report on the same marts |
| 6 | [olist-portfolio](https://github.com/guiarpi/olist-portfolio) | [Landing page](https://guiarpi.github.io/olist-portfolio/): how the projects connect and what they found |

## License

Code: MIT (see [LICENSE](LICENSE)). The Olist dataset and data derived from it are under the dataset's license,
[CC BY-NC-SA 4.0](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).
