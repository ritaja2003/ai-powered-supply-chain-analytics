# Architecture

## 1. Data Flow (as built)

```
┌────────────┐   ┌───────────────────────┐   ┌──────────────────────────────┐
│   Gmail    │──▶│ n8n workflow          │──▶│ Supabase PostgreSQL          │
│ daily CSV  │   │ • Gmail trigger       │   │ staging: stg_order_lines,    │
│ attachments│   │ • parse CSVs (JS)     │   │   stg_orders_aggregate (text)│
│ (IN + US)  │   │ • stage_file() call   │   │ etl_file_loads (load log)    │
└────────────┘   │ • label "processed"   │   └──────────────┬───────────────┘
                 └───────────────────────┘                  │
┌──────────────────────┐   ┌────────────────────────────────▼───────────────┐
│ Open Exchange Rates  │──▶│ Python / Pandas                                │
│ API (USD→INR, daily) │   │ • validate + clean (clean.py)                  │
└──────────────────────┘   │ • load star schema (load_star_schema.py)       │
                           │ • fx_rates (load_fx_rates.py)                  │
                           └────────────────────────┬───────────────────────┘
                                                    ▼
                           ┌────────────────────────────────────────────────┐
                           │ Star schema: fact_order_lines, fact_orders_    │
                           │ aggregate, dim_customers, dim_products,        │
                           │ dim_target_orders, dim_date, fx_rates          │
                           │ Views: v_kpi_* , v_fact_summary                │
                           └───────┬──────────────────────────┬─────────────┘
                                   ▼                          ▼
                  ┌──────────────────────────┐   ┌──────────────────────────┐
                  │ KPI validation (Python   │   │ Quadratic AI (read-only  │
                  │ from raw CSVs = SQL)     │   │ login), checked against  │
                  │ → kpi_summary.md         │   │ answer_key.md            │
                  └────────────┬─────────────┘   └────────────┬─────────────┘
                               └──────────────┬───────────────┘
                                              ▼
                               Business insights (reports/)
```

## 2. Layer Responsibilities

| Layer | Responsibility | Why it is separate |
|---|---|---|
| **Ingestion (n8n)** | Detect new emails, parse attachments, stage raw rows via `stage_file()`, label the email | Automation belongs outside analytics code. n8n only stages, so a bad file can never corrupt the star schema. |
| **Storage (PostgreSQL)** | Staging + star schema; flags as generated columns; changes via numbered migrations | Enforces types, keys and rules; every tool reads the same source of truth. |
| **Processing (Python)** | Validation, cleaning, all-or-nothing loads, FX rates | Testable; one place for the rules; rejected files are logged with reasons. |
| **KPI layer (SQL + Python)** | KPI views, plus an independent Python calculation from the raw CSVs | Two implementations must agree before numbers are reported. |
| **AI analysis (Quadratic)** | Natural-language analysis on `v_fact_summary` | Fast exploration; every answer checked against the answer key. |

## 3. Data Model: Star Schema

- **Facts:** `fact_order_lines` (one row per order × product) and `fact_orders_aggregate` (one row per order; flags rolled up from lines).
- **Dimensions:** `dim_customers`, `dim_products`, `dim_target_orders`, `dim_date`.
- **Supporting:** `fx_rates`, `etl_file_loads`, staging tables, `schema_migrations`.

Columns and decisions: [star_schema.md](../data_dictionary/star_schema.md), [data_dictionary.md](../data_dictionary/data_dictionary.md).

## 4. KPI Grain Rules

- **Line Fill Rate:** order lines. **Volume Fill Rate:** quantities.
- **On-Time %, In-Full %, OTIF %:** orders; an order counts only if every line does.
- Product and category breakdowns use line KPIs only.

## 5. Security Design

- Secrets only in the local, git-ignored `.env`; `.env.example` lists the names.
- Gmail OAuth and the Postgres credential live in n8n's encrypted store.
- RLS on every table with no public policies; views use `security_invoker`; API roles revoked.
- Quadratic uses `quadratic_reader` (member of `kpi_reader`): SELECT on analytics tables and views only, read-only transactions, 60 s timeout. Its password was set by the user and is not stored in the repository.
- The FX App ID is sent in a request header, never in URLs or logs.

## 6. Design Decisions

| Decision | Alternatives considered | Reason |
|---|---|---|
| Supabase-hosted PostgreSQL | Local PostgreSQL | No server to maintain; n8n and Quadratic can reach it; free tier |
| Session pooler connection | Direct connection | Direct host needs IPv6 |
| n8n stages raw text, Python validates (ELT) | Validate inside n8n | Rules in one tested place; raw rows kept for re-processing |
| Idempotent loads | Plain inserts | Duplicate files return `duplicate`; re-running loaders adds nothing |
| Flags recalculated (generated columns) | Trust supplied flags | Supplied India flags contradicted the dates on 93 lines |
| KPIs computed twice (SQL + Python) | One implementation | Independent agreement proves the logic |
| Read-only role for Quadratic | Reuse the `postgres` login | An AI tool must not be able to change data |
