# Data Dictionary

_Phase 2, 2026-12-15. Every column below was read from the actual CSVs in `data/raw/`. Ranges and counts come from [profiling_report.md](profiling_report.md). Design decisions are in [profiling_findings.md](profiling_findings.md) (F1–F7) and the target model in [star_schema.md](star_schema.md)._

**How to read this:**
- **Source column** is the header exactly as it appears in the CSV.
- **Target column** is the name in the PostgreSQL star schema.
- All dates in the source are text in `DD-MM-YYYY` format and are loaded as `DATE`.

## Source files

| File(s) | Grain (one row = …) | Rows | Target table |
|---|---|---|---|
| `historical/dim_customers.csv` | one customer account in one city | 35 | `dim_customers` |
| `historical/dim_products.csv` | one product (SKU) | 18 | `dim_products` |
| `historical/dim_targets_orders.csv` | one customer's service-level targets | 35 | `dim_target_orders` |
| `historical/fact_aggregate.csv`, `india/fact_aggregate_india_*.csv`, `usa/fact_aggregate_usa_*.csv` | one order | 13,467 + 128 + 57 | `fact_orders_aggregate` |
| `historical/fact_order_line.csv`, `india/fact_order_line_india_*.csv`, `usa/fact_order_line_usa_*.csv` | one product within one order (order line) | 24,195 + 226 + 109 | `fact_order_lines` |

The historical files cover both markets for orders placed 2025-03-01 → 2025-05-16. The daily files hold one region's orders for one day (2025-05-17), which is the shape of the emails n8n will receive.

---

## dim_customers

| Source column | Target column | Type | Description | Observed values / rules |
|---|---|---|---|---|
| `customer_id` | `customer_id` | INTEGER, PK | Customer account identifier | 35 unique, 789101–789903 |
| `customer_name` | `customer_name` | TEXT | Retail chain name | 25 distinct; the same chain can have several IDs (F2) |
| `city` | `city` | TEXT | Delivery city | `Ahmedabad` (12), `Vadodara` (12), `New Jersey, US` (11). New Jersey is a state (F3). |
| `currency` | `currency` | CHAR(3) | Billing currency | `INR` (24), `USD` (11) |
| — | `market` | TEXT, derived | Sales market | `India` if currency = INR, `USA` if currency = USD (F3) |

## dim_products

| Source column | Target column | Type | Description | Observed values / rules |
|---|---|---|---|---|
| `product_id` | `product_id` | INTEGER, PK | Product (SKU) identifier | 18 unique, 25891101–25891603 |
| `product_name` | `product_name` | TEXT, unique | Product name and pack size | e.g. `AM Milk 500`, `AM Tea 100` |
| `category` | `category` | TEXT | Product category | `Dairy` (12), `Food` (3), `beverages` (3) → standardised to `Beverages` (F7) |
| `price_INR` | `price_inr` | NUMERIC(10,2) | Unit list price for the Indian market, in INR | 10–300 |
| `price_USD` | `price_usd` | NUMERIC(10,2) | Unit list price for the US market, in USD | 1.0–9.0 (`AM Curd 250` = 2.5). A **separate price list**, not a conversion of `price_INR` (F6). |

## dim_target_orders

Source file: `dim_targets_orders.csv`. The table name follows the project spec (F7).

| Source column | Target column | Type | Description | Observed values / rules |
|---|---|---|---|---|
| `customer_id` | `customer_id` | INTEGER, PK, FK → `dim_customers` | Customer the targets apply to | 35, one row per customer |
| `ontime_target%` | `ontime_target_pct` | NUMERIC(5,2) | Target On-Time % | 75–92 |
| `infull_target%` | `infull_target_pct` | NUMERIC(5,2) | Target In-Full % | 65–82 |
| `otif_target%` | `otif_target_pct` | NUMERIC(5,2) | Target OTIF % | 49–75 |

Targets are percentages from 0 to 100 (not fractions from 0 to 1) and apply at **order level**.

## fact_orders_aggregate (order grain)

| Source column | Target column | Type | Description | Observed values / rules |
|---|---|---|---|---|
| `order_id` | `order_id` | VARCHAR(20), PK | Order identifier | 11–12 characters; prefixes `FAP`, `FMR`, `FMY`, `FJUN` |
| `customer_id` | `customer_id` | INTEGER, FK → `dim_customers` | Ordering customer | All exist in `dim_customers` |
| `order_placement_date` | `order_placement_date` | DATE, FK → `dim_date` | Date the order was placed | 2025-03-01 → 2025-05-17 |
| `on_time` | `src_on_time` | BOOLEAN | Supplied flag: every line of the order on time | Kept for reconciliation only (F4) |
| `in_full` | `src_in_full` | BOOLEAN | Supplied flag: every line of the order in full | Kept for reconciliation only (F4) |
| `otif` | `src_otif` | BOOLEAN | Supplied flag: on time and in full | Kept for reconciliation only (F4) |
| — | `on_time` | BOOLEAN | **Recalculated:** every line of the order has `on_time` | Rolled up from `fact_order_lines` by the pipeline |
| — | `in_full` | BOOLEAN | **Recalculated:** every line of the order has `in_full` | Rolled up from `fact_order_lines` |
| — | `otif` | BOOLEAN | **Recalculated:** `on_time AND in_full` at order level | Rolled up from `fact_order_lines` |
| — | `source_file` | TEXT | CSV the row was loaded from | Audit |
| — | `loaded_at` | TIMESTAMPTZ | When the row was loaded | Audit |

## fact_order_lines (order-line grain)

| Source column | Target column | Type | Description | Observed values / rules |
|---|---|---|---|---|
| `order_id` | `order_id` | VARCHAR(20), PK part, FK → `fact_orders_aggregate` | Order the line belongs to | |
| `product_id` | `product_id` | INTEGER, PK part, FK → `dim_products` | Product ordered | `(order_id, product_id)` is unique (F1) |
| `customer_id` | `customer_id` | INTEGER, FK → `dim_customers` | Ordering customer (same as the order header) | Always equals the order's customer |
| `order_placement_date` | `order_placement_date` | DATE, FK → `dim_date` | Date placed (same as the order header) | |
| `agreed_delivery_date` | `agreed_delivery_date` | DATE | Delivery date promised to the customer | Lead time 1–3 days (historical), 13–15 days (daily files, F5) |
| `actual_delivery_date` | `actual_delivery_date` | DATE | Date actually delivered | Delay from −1 to +3 days |
| `order_qty` | `order_qty` | INTEGER, > 0 | Units ordered | 20–500 |
| `delivery_qty` | `delivery_qty` | INTEGER, ≥ 0 | Units delivered | 16–500; never above `order_qty` in this data |
| `On Time` | `src_on_time` | BOOLEAN | Supplied flag | Wrong on 93/226 India daily lines (F4) |
| `In Full` | `src_in_full` | BOOLEAN | Supplied flag | |
| `On Time In Full` | `src_otif` | BOOLEAN | Supplied flag | |
| — | `on_time` | BOOLEAN, generated | `actual_delivery_date <= agreed_delivery_date` | Computed by the database |
| — | `in_full` | BOOLEAN, generated | `delivery_qty >= order_qty` | Computed by the database |
| — | `otif` | BOOLEAN, generated | `on_time AND in_full` | Computed by the database |
| — | `source_file`, `loaded_at` | TEXT, TIMESTAMPTZ | Audit columns | |

## Tables not in the source CSVs

| Table | Built from | Phase | Purpose |
|---|---|---|---|
| `dim_date` | Generated by SQL/Python (calendar) | 3 / 6 | Month, week, quarter and weekday attributes for time analysis |
| `fx_rates` | Open Exchange Rates API (historical daily rates) | 6 | USD ↔ INR rate per day, used to put both markets in one currency |
| `etl_file_loads` | Written by the loader | 4 / 5 | One row per processed file, so the same email attachment is never loaded twice |

Columns for these are defined in [star_schema.md](star_schema.md).

## Glossary

| Term | Meaning |
|---|---|
| **Order** | One purchase by one customer on one date (`order_id`). Can contain 1–9 products. |
| **Order line** | One product within an order (`order_id` + `product_id`). |
| **On time (line)** | Delivered on or before the agreed date. |
| **In full (line)** | Delivered quantity ≥ ordered quantity. |
| **On time / in full (order)** | **Every** line of the order is on time / in full. |
| **OTIF** | On Time In Full: both conditions hold (line or order level). |
| **LIFR** | Line Fill Rate: % of order lines delivered in full. |
| **VOFR** | Volume Fill Rate: total delivered qty / total ordered qty × 100. |
| **Market** | India (INR customers) or USA (USD customers). |
