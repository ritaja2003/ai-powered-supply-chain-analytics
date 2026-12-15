# Data

## Data source

The sample dataset comes from the tutorial course *End-to-End Supply Chain Analytics Project using AI Tools (Quadratic, n8n)* (`Dataset.zip`). It describes a fictional organic food manufacturer. Customer names are used only as sample labels, and the records are not real transactions. All credit for the dataset goes to the course authors.

The files are copied unchanged, and byte-for-byte comparison confirmed they match the originals.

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
| `india/fact_order_line_india_2025-05-17.csv` | 226 | Order lines for one day (India) |
| `usa/fact_aggregate_usa_2025-05-17.csv` | 57 | Orders for one day (USA) |
| `usa/fact_order_line_usa_2025-05-17.csv` | 109 | Order lines for one day (USA) |

Row counts come from `pandas.read_csv` (data rows, header excluded). A plain line count gets some files wrong, because their last row has no trailing newline.

## Rules
- **Raw data is immutable.** Transformations write to `processed/`, never back to `raw/`.
- **Raw CSVs are committed** so the project can be reproduced right after cloning. `.gitattributes` marks `data/raw/**` as `-text`, so Git never rewrites their line endings.
- **Processed outputs are git-ignored.** The pipeline regenerates them from the raw files.
- Column descriptions, types and data-quality findings will go in `docs/data_dictionary/` (Phase 2).
