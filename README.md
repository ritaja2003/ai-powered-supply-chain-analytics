# AI-Powered Supply Chain Analytics Platform

An end-to-end, automated analytics pipeline that ingests daily sales data from email, stores it in a cloud PostgreSQL star schema, calculates supply chain KPIs (OTIF, fill rates), and turns them into business insights using AI.

> **Status:** Phases 1–3 of 10 complete. Phase 4 (n8n Automation) in progress. See [PROJECT_STATUS.md](PROJECT_STATUS.md) for live progress.

---

## Business Problem

A Gujarat-based organic food manufacturer sells in **India** and the **United States**. It has supply chain problems in three areas:

- **Customer order management:** orders are not tracked consistently across regions.
- **Delivery performance:** customers report late and partial deliveries.
- **Inventory planning:** there is no reliable view of how much demand is actually fulfilled.

Management wants an automated solution that measures delivery reliability with industry-standard KPIs and shows where to act.

## Solution Architecture

```
Gmail (daily sales emails with CSV attachments)
   │
   ▼
n8n workflow ── extracts aggregate + order-line CSVs (India & USA)
   │            validates, standardizes dates, de-duplicates
   ▼
PostgreSQL on Supabase ── star schema (fact + dimension tables)
   │
   ▼
Python / Pandas ── cleaning, joins, date dimension, USD→INR conversion
   │                (Open Exchange Rates API)
   ▼
KPI layer (SQL + Python) ── Line Fill Rate, Volume Fill Rate, OT%, IF%, OTIF%
   │
   ▼
Quadratic AI ── AI-assisted analysis, validated against SQL/Python
   │
   ▼
Business insights & reporting
```

Full details: [docs/architecture/architecture.md](docs/architecture/architecture.md)

## Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| Ingestion | Gmail, n8n | Receive and automatically process daily CSV attachments |
| Storage | PostgreSQL (Supabase) | Cloud relational database, star schema |
| Processing | Python, Pandas | Cleaning, transformation, validation |
| Enrichment | Open Exchange Rates API | Historical USD→INR conversion |
| Analytics | SQL, Python | KPI calculations and business queries |
| AI analysis | Quadratic AI | AI-assisted spreadsheet analysis |
| Version control | Git, GitHub | Source control and project management |

## Data Model

Star schema designed from the profiled CSVs. See [star_schema.md](docs/data_dictionary/star_schema.md) (ER diagram and design decisions), [data_dictionary.md](docs/data_dictionary/data_dictionary.md) (every column) and the DDL in [database/schema/001_star_schema.sql](database/schema/001_star_schema.sql).

- **Fact tables:** `fact_orders_aggregate` (one row per order), `fact_order_lines` (one row per order × product)
- **Dimension tables:** `dim_customers`, `dim_products`, `dim_target_orders`, `dim_date`
- **Supporting tables:** `fx_rates` (daily USD↔INR), `etl_file_loads` (idempotent load log)
- **Delivery flags are recalculated** from dates and quantities, and the supplied flags are kept for reconciliation (see [profiling_findings.md](docs/data_dictionary/profiling_findings.md), F4).

## Supply Chain KPIs

| KPI | Grain | Formula |
|---|---|---|
| Total Orders | Order | Count of distinct orders |
| Total Order Lines | Line | Count of order lines |
| Line Fill Rate | Line | Lines delivered in full ÷ total lines × 100 |
| Volume Fill Rate | Quantity | Quantity delivered ÷ quantity ordered × 100 |
| On-Time % | Order | Orders delivered on/before agreed date ÷ total orders × 100 |
| In-Full % | Order | Orders delivered completely ÷ total orders × 100 |
| OTIF % | Order | Orders both on time and in full ÷ total orders × 100 |

## Repository Structure

```
AI-Supply-Chain-Analytics/
├── data/            # raw source CSVs (historical/, india/, usa/) and processed outputs (ignored)
├── database/        # schema DDL, migrations, seeds, validation scripts
├── n8n/             # exported n8n workflow JSON files
├── notebooks/       # exploratory Jupyter notebooks
├── src/             # Python package: ingestion, transformation, analytics, utils
├── sql/             # staging, transformation, KPI and business queries
├── reports/         # KPI analysis, business insights, visualizations
├── docs/            # architecture, data dictionary, phase notes, screenshots
├── tests/           # unit tests for transformations and KPI logic
├── .env.example     # documents required environment variables (no real values)
├── requirements.txt
└── PROJECT_STATUS.md
```

## Getting Started

**Prerequisites:** Python 3.10+, Git, a Supabase account, an n8n instance (cloud or self-hosted), and an Open Exchange Rates App ID.

```bash
git clone https://github.com/ritaja2003/ai-powered-supply-chain-analytics.git
cd ai-powered-supply-chain-analytics

python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env   # then fill in your own values; .env is never committed
```

### Run data profiling and tests

```bash
python -m src.analytics.profile_raw_data   # writes docs/data_dictionary/profiling_report.md
python -m pytest                           # unit tests for the data-quality checks
```

### Set up the database (Supabase)

Create a Supabase project, put its Session pooler details in `.env`, then:

```bash
python -m src.db_setup.check_connection   # can Python reach the database?
python -m src.db_setup.apply_schema       # create tables + calendar (one transaction)
python -m src.db_setup.migrate            # apply later changes (staging tables, stage_file)
python -m src.db_setup.verify_schema      # prove keys, constraints and flag logic work
```

Full walkthrough: [phase_03_supabase_setup.md](docs/project_phases/phase_03_supabase_setup.md). ### Automate ingestion (n8n)

Requires Node.js 24+. Install with `npm install -g n8n`, start with `n8n start`, then follow [phase_04_n8n_automation.md](docs/project_phases/phase_04_n8n_automation.md). Setup for the FX API will be added in Phase 6.

## Project Roadmap

| # | Phase | Status |
|---|---|---|
| 1 | Project Initialization | ✅ Complete |
| 2 | Dataset Exploration & Data Dictionary | ✅ Complete |
| 3 | PostgreSQL / Supabase Setup | ✅ Complete |
| 4 | n8n Automation | 🟡 In progress |
| 5 | Python Data Processing | Pending |
| 6 | Date & Currency Transformation | Pending |
| 7 | Supply Chain KPI Development | Pending |
| 8 | Quadratic AI Analysis | Pending |
| 9 | Business Insights | Pending |
| 10 | Final Documentation | Pending |

## Security

No credentials are stored in this repository. All secrets (database URL, API keys, Gmail access) are loaded from a local `.env` file, which is excluded by `.gitignore`. See [.env.example](.env.example) for the required variables.
