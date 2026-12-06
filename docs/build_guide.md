# Build guide: Power BI Desktop, step by step

This guide builds the report from scratch in Power BI Desktop on Windows (a VM is fine). It takes
about 2–3 hours the first time. Each step says where to click; when something doesn't match what you
see, the "If it goes wrong" notes cover the usual causes.

You'll end with a 4-page report: **Overview, Sellers, Delivery & reviews, Customers**, plus a hidden
**Validation** page that proves the numbers match the platform.

---

## Step 0 · Get the data files into Windows

On the Mac, in this repo:

```bash
python export/export_model.py
```

This writes 5 Parquet files to `data/` and prints `Validation passed`. Then get the folder into Windows.
**Option B is simpler.**

- **Option A, shared folder:** in VMware, open *Virtual Machine > Settings > Options > Shared Folders*,
  enable sharing and add the `olist-powerbi-dashboard` folder. In Windows it appears as
  `\\vmware-host\Shared Folders\olist-powerbi-dashboard\`.
- **Option B, copy (recommended):** copy the whole `olist-powerbi-dashboard` folder to
  `C:\olist-powerbi-dashboard\`. Power BI then reads a normal local path, and refreshes are faster.

Use the latest Power BI Desktop (Microsoft Store or microsoft.com/power-bi/desktop).

---

## Step 1 · New report and theme

1. Open Power BI Desktop and choose **Blank report**.
2. **View** tab → **Themes** dropdown (the arrow at the right of the theme gallery) → **Browse for themes**.
3. Pick `theme\olist-theme.json`. Visuals now use the portfolio's navy/coral palette on a light grey page.
4. **File → Save as** → `C:\olist-powerbi-dashboard\report\olist_dashboard.pbix`. Save often.

---

## Step 2 · The DataFolder parameter

Every query reads its file from one folder parameter, so moving the files only means changing one value.

1. **Home → Transform data** (opens Power Query Editor).
2. **Home → Manage Parameters → New Parameter**:
   - Name: `DataFolder`
   - Type: **Text**
   - Suggested values: Any value
   - Current Value: `C:\olist-powerbi-dashboard\data\` (keep the trailing backslash; use the shared-folder
     path for option A)
3. **OK**.

---

## Step 3 · Load the five tables

Repeat for `fact_orders`, `dim_customer`, `dim_seller`, `dim_state` and `dim_date`:

1. In Power Query Editor: **Home → New Source → Blank Query**.
2. Right-click the new `Query1` in the Queries pane → **Rename** → the table name (for example `fact_orders`).
3. **Home → Advanced Editor**, select everything, and paste the contents of `powerquery\<table>.pq`.
   **Done**.
4. Check the preview shows rows and the column icons look right: calendar for dates, `123` for whole
   numbers, `$` for money, `✓✗` for true/false.

Then **Home → Close & Apply**. Loading takes a few seconds.

**If it goes wrong**
- *"DataFormat.Error: ... could not find file"*: the parameter path is wrong or lacks the trailing `\`.
- *Expression.Error about `DataFolder`*: the parameter isn't named exactly `DataFolder`.
- *A column shows errors after typing*: check the column name in the `.pq` file matches the preview
  (names are case sensitive).

---

## Step 4 · Model: relationships, date table, sorting

Open **Model view** (third icon on the left bar).

### 4a · Relationships

Power BI may auto-create some. Delete any it made (right-click the line → **Delete**), then
**Home → Manage relationships → New** for each:

| From (many side) | To (one side) | Cardinality | Cross-filter | Active |
|---|---|---|---|---|
| `fact_orders[order_date]` | `dim_date[date]` | Many to one | Single | **Yes** |
| `fact_orders[delivered_date]` | `dim_date[date]` | Many to one | Single | **No** (inactive) |
| `fact_orders[customer_state]` | `dim_state[state_code]` | Many to one | Single | Yes |
| `fact_orders[customer_unique_id]` | `dim_customer[customer_unique_id]` | Many to one | Single | Yes |

`dim_seller` stays **unconnected** on purpose. An order can have several sellers, and seller metrics
are already computed at seller grain in the marts. The seller page slices `dim_seller` by its own columns.

### 4b · Mark the date table

In the **Data** pane, select `dim_date` → **Table tools** ribbon → **Mark as date table** → choose the
`date` column → **OK**. Time-intelligence measures (`GMV Previous Month`, `GMV YTD`) need this.

### 4c · Sort columns that shouldn't sort alphabetically

In **Table view** (second icon on the left), select the column, then **Column tools → Sort by column**:

| Column | Sort by |
|---|---|
| `dim_date[month_name]` and `dim_date[month_short]` | `month_num` |
| `dim_date[year_month]` | `year_month_sort` |
| `dim_customer[segment_label]` | `segment_sort` |
| `dim_seller[revenue_tier]` | `revenue_tier_sort` |
| `dim_seller[delivered_orders_band]` | `delivered_orders_band_sort` |
| `dim_state[region]` | `region_sort` |

### 4d · Tidy up

- Hide the key and sort columns from report view: right-click → **Hide in report view**. That means
  `fact_orders[customer_unique_id]`, `fact_orders[customer_state]`, `fact_orders[order_date]`,
  `fact_orders[delivered_date]` and every `*_sort` column. Users then pick dimensions from the dim tables.
- `dim_state[state_name]`: **Column tools → Data category → State or Province** (only needed for maps).

---

## Step 5 · Measures

1. **Home → Enter data**, name the table `_Measures`, **Load**.
2. For each measure in `dax\measures.dax`: select `_Measures` in the Data pane → **New measure** → paste
   the formula (the line starting with the measure name and any lines below it up to the next comment) →
   Enter.
3. With the measure selected, set its format in **Measure tools** (the format is noted above each measure),
   and type the display folder in **Model view → Properties → Display folder** (Orders, Delivery, Reviews,
   Sellers, Customers).
4. When all measures exist, delete `Column1` from `_Measures`. The table moves to the top of the Data pane
   with a calculator icon.

Start with the `[validated]` ones, then do Step 6 before building pages.

**If it goes wrong**
- *"The syntax for ... is incorrect"*: usually a smart quote or a missing parenthesis from copying; paste
  into Notepad first if your clipboard converts quotes.
- *A measure referencing another shows an error*: create the referenced measure first (the file is in
  dependency order).

---

## Step 6 · Validate before building anything

1. Add a page (**+** at the bottom), rename it `Validation`.
2. Insert a **Table** visual and drag in every `[validated]` measure.
3. Compare each with `docs\validation.md`. They must match at the precision shown. For example,
   `[GMV]` is 15,843,553.24 (set 2 decimals while checking) and `[Late Delivery Rate]` is 6.77%.
4. For the route rates, add `fact_orders[route_type]` to a second table with `[Late Delivery Rate]`:
   Interstate 8.09%, Same state 4.52%.

A mismatch is a real problem: check the relationships (Step 4a) and the measure text before moving on.
When everything matches, right-click the page tab → **Hide page**.

---

## Step 7 · Build the pages

Page size: **Format page → Canvas settings → 16:9**. Leave a 16 px margin and align visuals to a grid
(**View → Gridlines** and **Snap to grid**). Give each visual a title that states the finding, not the
field names. For example, "43% of sellers never reach 5 deliveries" instead of "Share of Sellers by band".

### Page 1 · Overview

| Visual | Fields | Settings |
|---|---|---|
| Text box | "Olist marketplace, 2016–2018" | 20 pt, navy |
| Slicer (tile) | `dim_date[year]` | Style: Tile |
| Slicer (dropdown) | `dim_state[region]` | |
| 6 × Card | `GMV`, `Orders`, `Late Delivery Rate`, `Review Gap`, `Top 5% Seller Revenue Share`, `One-Time Customer Share` | The last two don't respond to slicers (seller and customer grain): add subtitle "all time" |
| Line chart | X: `dim_date[month_start]` (**not** the date hierarchy: click the dropdown on the field → `month_start`) · Y: `GMV` | Filter on this visual: `dim_date[date]` between 2017-01-01 and 2018-08-31 (earlier and later months are partial) |
| Line and clustered column | X: `dim_date[month_start]` · Column y: `Delivered Orders` · Line y: `Late Delivery Rate` | Same date filter |
| Bar chart | Y: `dim_state[region]` · X: `Late Delivery Rate` | Sort by region; data labels on |

### Page 2 · Sellers

| Visual | Fields | Settings |
|---|---|---|
| 4 × Card | `Sellers`, `Top 5% Seller Revenue Share`, `At-Risk Sellers`, `Insufficient History Share` | |
| Clustered column | X: `dim_seller[delivered_orders_band]` · Y: `Share of Sellers`, `Share of Seller Revenue` | Title: "43% of sellers never reach 5 deliveries"; sort by band |
| Clustered bar | Y: `dim_seller[revenue_tier]` · X: `Share of Seller Revenue`, `Share of Sellers` | Sort by tier |
| Line chart (Pareto) | X: `dim_seller[revenue_percentile]` · Y: `Cumulative Revenue Share` | X-axis type **Continuous**; Analytics pane → constant X lines at 5 and 20 |
| Donut | Legend: `dim_seller[risk_status]` · Values: `Sellers` | Colors: healthy blue, insufficient_history grey, at_risk coral |
| Table | `seller_id`, `seller_state`, `revenue_tier`, `risk_status`, `delivered_orders`, `Seller Revenue`, `Seller Late Rate`, `avg_review_score` | Filter `seller_id` → Top N 20 by `Seller Revenue`; conditional formatting (background) on `Seller Late Rate` |
| Slicers | `dim_seller[seller_region]`, `dim_seller[revenue_tier]` | |

### Page 3 · Delivery & reviews

| Visual | Fields | Settings |
|---|---|---|
| 4 × Card | `Late Delivery Rate`, `Avg Days to Deliver`, `Avg Review On Time`, `Avg Review Late` | |
| Bar chart | Y: `dim_state[state_code]` · X: `Late Delivery Rate` | Sort descending; visual filter `Delivered Orders` ≥ 100; Analytics → Constant line → value fx → `National Late Rate` |
| Matrix (route heatmap) | Rows: `fact_orders[seller_state]` · Columns: `dim_state[region]` · Values: `Late Delivery Rate` | Filter `seller_state` → Top N 6 by `Delivered Orders`; Cell elements → Background color on (light to coral) |
| Clustered column | X: `fact_orders[is_late_delivery]` · Y: `Negative Review Rate` | Visual filter `is_delivered` = True; rename axis "Delivered late?" |
| Scatter | Values: `dim_state[state_code]` · X: `Late Delivery Rate` · Y: `Avg Review` · Size: `Delivered Orders` | Category labels on |
| Slicer | `fact_orders[route_type]` | |

### Page 4 · Customers

| Visual | Fields | Settings |
|---|---|---|
| 4 × Card | `Customers`, `One-Time Customer Share`, `Repeat Customers`, `Avg Customer Spend` | |
| Stacked bar | Y: `dim_customer[segment_label]` · X: `Customers` · Legend: `dim_customer[segment_group]` | Sorted by segment; visual filter `segment_group` is not "No delivered order" |
| Clustered bar | Y: `dim_customer[segment_label]` · X: `Share of Customers`, `Share of Customer Spend` | Same filter |
| Table | `segment_label`, `Customers`, `Avg Customer Spend`, `recency_days` (Average), `avg_review_score` (Average) | |
| Text box | "97% of customers buy once, and a bad first order barely changes that. See olist-product-analytics notebook 01." | |

**If it goes wrong**
- *A chart shows one bar for everything*: the field came from an unrelated table. Seller visuals need
  `dim_seller` fields, and order visuals need `dim_date`, `dim_state`, `dim_customer` or `fact_orders` fields.
- *Months appear in alphabetical order*: redo the sort-by-column (4c), or use `month_start` on the axis.
- *Map visuals are disabled*: **File → Options → Security → Use Map and Filled Map visuals**. The bar
  charts above don't need maps.

---

## Step 8 · Save, screenshot, hand back

1. **File → Save** (`report\olist_dashboard.pbix`).
2. Optional, and good to have in git: **File → Save as** → type **Power BI project (.pbip)** into
   `report\pbip\`. This saves the model and measures as text files that diff in git (TMDL). If the option
   is missing: **File → Options → Preview features → Power BI Project (.pbip) save option**.
3. Screenshot each page (**Win + Shift + S**, window snip) into `screenshots\` as `01_overview.png`,
   `02_sellers.png`, `03_delivery_reviews.png`, `04_customers.png`.
4. Copy `report\` and `screenshots\` back to the Mac repo (or they're already there with option A).
