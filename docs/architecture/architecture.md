# Architecture

## 1. Data Flow

```
┌────────────┐    ┌──────────────────────┐    ┌──────────────────────────┐
│   Gmail    │───▶│   n8n workflow       │───▶│ PostgreSQL (Supabase)    │
│ daily CSV  │    │ • Gmail trigger      │    │ • fact_orders_aggregate  │
│ attachments│    │ • extract 2 CSVs     │    │ • fact_order_lines       │
│ (IN + US)  │    │ • parse → JSON       │    │ • dim_customers          │
└────────────┘    │ • validate, dedupe   │    │ • dim_products           │
                  │ • standardize dates  │    │ • dim_target_orders      │
                  └──────────────────────┘    └────────────┬─────────────┘
                                                           │ SQL
                  ┌──────────────────────┐                 ▼
                  │ Open Exchange Rates  │    ┌──────────────────────────┐
                  │ API (USD→INR)        │───▶│ Python / Pandas          │
                  └──────────────────────┘    │ • clean & validate       │
                                              │ • dim_date               │
                                              │ • exchange_rates         │
                                              │ • fact_summary           │
                                              └────────────┬─────────────┘
                                                           ▼
                  ┌──────────────────────┐    ┌──────────────────────────┐
                  │ Business insights &  │◀───│ KPI layer (SQL + Python) │
                  │ reports              │    │ + Quadratic AI analysis  │
                  └──────────────────────┘    └──────────────────────────┘
```

## 2. Layer Responsibilities

| Layer | Responsibility | Why it is separate |
|---|---|---|
| **Ingestion (n8n)** | Detect new emails, extract attachments, light validation, load to DB | Automation and scheduling belong outside analytics code. n8n gives retries and visual monitoring. |
| **Storage (PostgreSQL)** | Single source of truth in a star schema | Enforces types, keys and relationships, and supports SQL from every downstream tool. |
| **Processing (Python)** | Heavy cleaning, joins, enrichment (dates, FX) | Pandas is more flexible than n8n for multi-table logic and is unit-testable. |
| **KPI layer (SQL + Python)** | Business metric definitions | Computing each KPI two ways lets us cross-validate the numbers. |
| **AI analysis (Quadratic)** | Exploratory, natural-language analysis | Speeds up insight generation. Its outputs are always checked against SQL/Python. |

## 3. Data Model: Star Schema

A **star schema** keeps measurable events (facts) in central tables and descriptive attributes (dimensions) in surrounding tables. It suits analytics because queries are simple joins of facts to dimensions, and aggregations stay fast.

- **Facts:** `fact_order_lines` (one row per order line, the finest grain) and `fact_orders_aggregate` (one row per order).
- **Dimensions:** `dim_customers`, `dim_products`, `dim_target_orders` (customer-level OT/IF/OTIF targets), plus `dim_date`.

Exact columns, keys and types were designed in **Phase 2** from the real CSV files. See [star_schema.md](../data_dictionary/star_schema.md) (ER diagram, decisions D1–D12) and [data_dictionary.md](../data_dictionary/data_dictionary.md). Supporting tables: `fx_rates` and `etl_file_loads`. `dim_date` is created in Phase 3 together with the schema.

## 4. KPI Grain Rules

Orders and order lines must never be confused:

- **Line Fill Rate:** calculated at **order-line** level.
- **Volume Fill Rate:** calculated from **quantities** (delivered ÷ ordered).
- **On-Time %, In-Full %, OTIF %:** calculated at **order** level.

## 5. Security Design

- Secrets live only in a local `.env` file (git-ignored). `.env.example` documents the variable names.
- Gmail and Supabase credentials are stored inside n8n's encrypted credential store and configured by the user in the n8n UI.
- Workflows exported to `n8n/workflows/` are checked for embedded credentials before every commit.

## 6. Design Decisions

| Decision | Alternatives considered | Reason |
|---|---|---|
| Supabase-hosted PostgreSQL | Local PostgreSQL | No local server to maintain, n8n and Quadratic can reach it, and it has a free tier |
| Idempotent loads (planned) | Plain inserts | Re-sent emails must not create duplicate rows |
