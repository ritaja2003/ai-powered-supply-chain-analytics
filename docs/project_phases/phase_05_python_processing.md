# Phase 5: Python Data Processing

**Goal:** validate the raw data and load the star schema in Supabase.

## What was built
| File | Purpose |
|---|---|
| `src/transformation/clean.py` | Pure validate/clean functions for customers, products, targets, orders, order lines. Same code for historical CSVs and n8n staging rows (all text). |
| `src/ingestion/load_star_schema.py` | Loader: dimensions (upsert) -> historical facts -> staged daily batches (market + day). Each batch is one transaction. |
| `database/migrations/003_load_log_details.sql` | Adds `error_message`, `processed_at` to `etl_file_loads`. |
| `tests/test_clean.py` | 21 tests (bad dates, flags, quantities, orphans, header mismatch, real files). |

## Rules applied
- Dates parsed as DD-MM-YYYY; money kept as exact decimals; `beverages` -> `Beverages`.
- Daily files: every customer must bill in the market's currency; lines must match their order header.
- Line flags are recalculated by PostgreSQL (generated columns) **and** by Python; the loader aborts if they disagree.
- Order flags = roll-up of line flags (on time only if every line is). Supplied flags kept as `src_*`.
- Invalid batches are marked `rejected` with the reasons; nothing partial is written.
- Re-running is safe: dimensions upsert, loaded files are skipped.

## Run
```powershell
python -m src.db_setup.migrate
python -m src.ingestion.load_star_schema --dry-run
python -m src.ingestion.load_star_schema
```

## Result (2026-12-16)
| Check | DB | Source CSVs |
|---|---|---|
| Customers / products / targets | 35 / 18 / 35 | 35 / 18 / 35 |
| Orders | 13,652 | 13,652 |
| Order lines | 24,530 | 24,530 |
| Sum order_qty / delivery_qty | 5,756,023 / 5,560,272 | same |
| Orders without lines, NULL order flags | 0, 0 | |
| Order flags Python vs DB | 0 disagreements | |
| Market split (orders) | India 9,466, USA 4,186 | |
| Supplied vs recalculated flags | India daily: 93 lines / 71 orders (finding F4); historical and USA: 0 | |

All 9 files `loaded`. A second run loaded nothing new.

✅ **Phase 5 complete.** Next: Phase 6 (Date & Currency: Open Exchange Rates into `fx_rates`).
