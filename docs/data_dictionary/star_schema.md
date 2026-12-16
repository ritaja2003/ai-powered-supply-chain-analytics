# Star Schema Design

_Phase 2, 2026-12-15. Built from the profiled CSVs ([data_dictionary.md](data_dictionary.md), [profiling_findings.md](profiling_findings.md)). The DDL is in [`database/schema/001_star_schema.sql`](../../database/schema/001_star_schema.sql). It is a **design draft**: it has not yet been run against a database. It will be executed and verified in Phase 3 (Supabase)._

## ER diagram

```mermaid
erDiagram
    dim_customers ||--o{ fact_orders_aggregate : places
    dim_customers ||--o{ fact_order_lines : "ordered by"
    dim_customers ||--|| dim_target_orders : "has targets"
    dim_products  ||--o{ fact_order_lines : "ordered as"
    dim_date      ||--o{ fact_orders_aggregate : "placed on"
    dim_date      ||--o{ fact_order_lines : "placed on"
    dim_date      ||--o{ fx_rates : "rate for"
    fact_orders_aggregate ||--|{ fact_order_lines : contains

    dim_customers {
        int customer_id PK
        text customer_name
        text city
        char currency
        text market "generated: India / USA"
    }
    dim_products {
        int product_id PK
        text product_name UK
        text category
        numeric price_inr
        numeric price_usd
    }
    dim_target_orders {
        int customer_id PK, FK
        numeric ontime_target_pct
        numeric infull_target_pct
        numeric otif_target_pct
    }
    dim_date {
        date date_key PK
        smallint year
        smallint month
        char year_month
        smallint iso_week
        boolean is_weekend
    }
    fact_orders_aggregate {
        varchar order_id PK
        int customer_id FK
        date order_placement_date FK
        boolean on_time "roll-up of lines"
        boolean in_full "roll-up of lines"
        boolean otif "roll-up of lines"
        boolean src_on_time "as supplied"
    }
    fact_order_lines {
        varchar order_id PK, FK
        int product_id PK, FK
        int customer_id FK
        date order_placement_date FK
        date agreed_delivery_date
        date actual_delivery_date
        int order_qty
        int delivery_qty
        boolean on_time "generated"
        boolean in_full "generated"
        boolean otif "generated"
    }
    fx_rates {
        date rate_date PK, FK
        char base_currency PK
        char quote_currency PK
        numeric rate
    }
```

Supporting table not drawn: `etl_file_loads` (one row per processed file, for idempotent loads).

## Grain

The most important design rule: **always know what one row means.**

| Table | One row = | Key |
|---|---|---|
| `fact_order_lines` | one product within one order | `(order_id, product_id)` |
| `fact_orders_aggregate` | one order | `order_id` |
| `dim_customers` | one customer account in one city | `customer_id` |
| `dim_products` | one product | `product_id` |
| `dim_target_orders` | one customer's targets | `customer_id` |
| `dim_date` | one calendar day | `date_key` |
| `fx_rates` | one currency pair on one day | `(rate_date, base_currency, quote_currency)` |

**KPI → table:**
- **Line Fill Rate** and **Volume Fill Rate** are line-level, so they come from `fact_order_lines`.
- **On-Time %**, **In-Full %** and **OTIF %** are order-level, so they come from `fact_orders_aggregate`.

Counting rows in the wrong table is the classic mistake the spec warns about. An order with 3 lines, one of them late, is **1 late order**, not 3.

## Design decisions

| # | Decision | Why |
|---|---|---|
| D1 | **Line flags are `GENERATED` columns** computed by PostgreSQL from dates and quantities. | Implements F4 inside the database: a wrong supplied flag physically cannot reach a KPI, whatever loads the data. |
| D2 | **Supplied flags kept as `src_*`.** | Lets us reconcile and report how often the source system is wrong (93 India lines today) instead of silently discarding evidence. |
| D3 | **Order flags are a roll-up of the line flags** (an order is on time only if every line is), written by the Python loader. A `CHECK` enforces `otif = on_time AND in_full`. | Order-level KPIs must agree with line-level facts. PostgreSQL can't generate a column from other rows, so the loader computes the roll-up. The same roll-up is re-checked in SQL in Phase 7. |
| D4 | **Keys are the natural source IDs** (`customer_id`, `product_id`, `order_id`), not generated surrogate keys. | They are already unique and stable (F1), and nothing in the data changes over time (no price or city history). Surrogates would add joins with no benefit. We would revisit this if slowly changing attributes appear. |
| D5 | **`customer_id` and `order_placement_date` are repeated on order lines.** | Line-level KPIs by customer or month can join straight to the dimensions without going through the order table. Verified: on every line in all 3 batches they equal the order header, and every order has lines. |
| D6 | **Money is `NUMERIC(10,2)`, never float.** | Floats can't store values like 2.5 or 0.1 exactly, which causes rounding drift in totals (F7). |
| D7 | **No money columns stored in the facts.** Order value = `qty × price` (by market currency) × the FX rate of the order date, computed in a view in Phase 6. | Prices and FX are reference data. Storing computed values would go stale if a rate is corrected. US lines use `price_usd`, Indian lines `price_inr` (F6). |
| D8 | **`market` is derived from `currency`** as a generated column. | It's the only reliable region signal in the data (F3). |
| D9 | **`dim_date` key is a `DATE`**, not an integer like `20250517`. | Native date type: date arithmetic and readable joins, with no conversion step. |
| D10 | **`etl_file_loads` table** records every processed file. | n8n can re-run safely: a file already marked `loaded` is skipped, so totals are never doubled. |
| D11 | **Audit columns** `source_file` and `loaded_at` on facts. | Any number can be traced back to the exact email attachment it came from. |
| D12 | **Agreed / actual delivery dates have no FK to `dim_date`.** | They are only used to compare against each other, not to slice by calendar. This avoids failed loads when a future delivery date falls outside the date table (F5). |

## Constraints that encode the profiling results

| Constraint | Source finding |
|---|---|
| PKs on `customer_id`, `product_id`, `order_id`, `(order_id, product_id)` | F1: all keys unique |
| FKs from facts to every dimension | All foreign keys valid in the profiling |
| `currency IN ('INR','USD')` | Only two currencies observed |
| `category IN ('Dairy','Food','Beverages')` | F7: casing standardised before load |
| `order_qty > 0`, `delivery_qty >= 0` | Observed ranges 20–500 and 16–500 |
| `agreed_delivery_date >= order_placement_date` | Lead time is always 1–15 days |
| Target percentages `BETWEEN 0 AND 100` | Observed 49–92 |

If a future file breaks one of these rules, the load **fails loudly** instead of corrupting the KPIs. The Python loader (Phase 5) runs the same checks first, so the error message says what is wrong, not just which constraint failed.

## Load flow

```
CSV ─► Python: validate (src/utils/data_quality.py) ─► rename + clean (F7)
    ─► upsert dims ─► insert fact_orders_aggregate (src_* flags)
    ─► insert fact_order_lines (DB generates flags)
    ─► update order roll-up flags ─► log to etl_file_loads (incl. flag mismatches)
```

## Out of scope / to revisit
- **Over-delivery:** `in_full = delivery_qty >= order_qty` treats over-delivery as in full. There are 0 cases today.
- **Late-arriving deliveries:** a real feed would send orders before their delivery dates exist. The daily files already carry actual dates (F5), so delivery columns are `NOT NULL` for now.
- **Row-level security in Supabase:** decided in Phase 3. The tables will be used only through a server-side connection, not exposed to the browser.
