# Data

Source: the tutorial dataset for this project (the course's `Dataset.zip`). The files are copied unchanged, and byte-for-byte comparison confirmed they match the originals.

## Layout

| Folder | Contents | Used by |
|---|---|---|
| `raw/historical/` | Initial bulk load: all dimension tables plus historical facts (India + USA combined) | Phase 3: initial PostgreSQL load |
| `raw/india/` | Daily email attachments for India (aggregate + order lines) | Phase 4: n8n ingestion |
| `raw/usa/` | Daily email attachments for USA (aggregate + order lines) | Phase 4: n8n ingestion |
| `processed/` | Cleaned outputs produced by the Python pipeline | Phases 5–8 |

## Files

| File | Rows (excl. header) | Grain |
|---|---|---|
| `historical/dim_customers.csv` | 35 | One row per customer (city, currency) |
| `historical/dim_products.csv` | 18 | One row per product (price in INR and USD) |
| `historical/dim_targets_orders.csv` | 35 | One row per customer: OT / IF / OTIF targets (%) |
| `historical/fact_aggregate.csv` | 13,467 | One row per order |
| `historical/fact_order_line.csv` | 24,195 | One row per order line (order × product) |
| `india/fact_aggregate_india_2025-05-17.csv` | 128 | Orders for one day (India) |
| `india/fact_order_line_india_2025-05-17.csv` | 225 | Order lines for one day (India) |
| `usa/fact_aggregate_usa_2025-05-17.csv` | 56 | Orders for one day (USA) |
| `usa/fact_order_line_usa_2025-05-17.csv` | 109 | Order lines for one day (USA) |

Row counts are line counts minus the header. They will be re-checked with Pandas during profiling in Phase 2.

## Rules
- **Raw data is immutable.** Transformations write to `processed/`, never back to `raw/`.
- **CSV/Excel/Parquet files are git-ignored.** The dataset comes from course material, so it is not redistributed in this public repo. To reproduce the project, place the files in the folders above.
- Column descriptions, types and data-quality findings will go in `docs/data_dictionary/` (Phase 2).
