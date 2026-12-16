# AI-Powered Supply Chain Analytics Platform

An end-to-end, automated analytics pipeline that ingests daily sales data from email, stores it in a cloud PostgreSQL star schema, calculates supply chain KPIs (OTIF, fill rates), and turns them into business insights using AI.

> **Status:** ✅ All 10 phases complete. See [PROJECT_STATUS.md](PROJECT_STATUS.md) for the full log.

**Headline results** (orders placed 2025-03-01 to 2025-05-17, India + USA):

| Volume Fill Rate | Line Fill Rate | On-Time % | In-Full % | **OTIF %** | Undelivered value |
|---|---|---|---|---|---|
| 96.60 % | 65.95 % | 59.23 % | 52.62 % | **28.77 %** | ₹33.0M (3.44 %) |

Every number is computed twice (SQL views and an independent Python calculation from the raw CSVs) and both agree. Findings and recommended actions: [business_insights.md](reports/business_insights/business_insights.md).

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
n8n workflow ── finds new emails, parses aggregate + order-line CSVs (India & USA),
   │            stages raw rows via stage_file(), labels the email "processed"
   ▼
PostgreSQL on Supabase ── staging tables (raw text) + star schema (fact + dimension tables)
   │
   ▼
Python / Pandas ── validation, cleaning, star-schema load, flag recalculation,
   │                USD→INR rates (Open Exchange Rates API)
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

---

## Build Journey: Phase by Phase

Detailed guides live in [docs/project_phases/](docs/project_phases/).

| # | Phase | Status |
|---|---|---|
| 1 | [Project Initialization](#phase-1-project-initialization-) | ✅ Complete |
| 2 | [Dataset Exploration & Data Dictionary](#phase-2-dataset-exploration--data-dictionary-) | ✅ Complete |
| 3 | [PostgreSQL / Supabase Setup](#phase-3-postgresql--supabase-setup-) | ✅ Complete |
| 4 | [n8n Automation](#phase-4-n8n-automation-) | ✅ Complete |
| 5 | [Python Data Processing](#phase-5-python-data-processing-) | ✅ Complete |
| 6 | [Date & Currency](#phase-6-date--currency-) | ✅ Complete |
| 7 | [Supply Chain KPI Development](#phase-7-supply-chain-kpi-development-) | ✅ Complete |
| 8 | [Quadratic AI Analysis](#phase-8-quadratic-ai-analysis-) | ✅ Complete |
| 9 | [Business Insights](#phase-9-business-insights-) | ✅ Complete |
| 10 | [Final Documentation](#phase-10-final-documentation-) | ✅ Complete |

### Phase 1: Project Initialization ✅

**What we did:** created the repository, folder structure, Python dependencies, environment-variable template and Git rules that keep secrets out of GitHub.

**Result:** a clean, documented skeleton on GitHub; `.env` is git-ignored from the first commit.

| Area | Files / folders |
|---|---|
| Root | [`README.md`](README.md), [`PROJECT_STATUS.md`](PROJECT_STATUS.md), [`requirements.txt`](requirements.txt), [`.env.example`](.env.example), [`.gitignore`](.gitignore), [`.gitattributes`](.gitattributes), [`pytest.ini`](pytest.ini) |
| Docs | [`docs/architecture/architecture.md`](docs/architecture/architecture.md), [`docs/project_phases/phase_01_initialization.md`](docs/project_phases/phase_01_initialization.md) |
| Skeleton | [`data/`](data/), [`database/`](database/), [`n8n/`](n8n/), [`notebooks/`](notebooks/), [`src/`](src/), [`reports/`](reports/), [`tests/`](tests/) |

### Phase 2: Dataset Exploration & Data Dictionary ✅

**What we did:** committed the 9 source CSVs, wrote reusable data-quality checks and a profiler, recorded every finding, and designed the star schema from the real columns (no invented fields).

**Result:**
- Historical data: 13,467 orders and 24,195 order lines (2025-03-01 → 2025-05-16).
- Daily files for 2025-05-17: India 128 orders / 226 lines, USA 57 orders / 109 lines.
- 7 findings (F1–F7). The key one, **F4**: India's supplied `On Time` flag contradicts the dates on 93 lines, so flags are recalculated from dates and quantities.

| Area | Files / folders |
|---|---|
| Data | [`data/raw/historical/`](data/raw/historical/) (5 CSVs), [`data/raw/india/`](data/raw/india/) (2), [`data/raw/usa/`](data/raw/usa/) (2), [`data/README.md`](data/README.md) |
| Code | [`src/utils/data_quality.py`](src/utils/data_quality.py), [`src/analytics/profile_raw_data.py`](src/analytics/profile_raw_data.py) |
| Tests | [`tests/test_data_quality.py`](tests/test_data_quality.py) |
| Docs | [`docs/data_dictionary/profiling_report.md`](docs/data_dictionary/profiling_report.md), [`profiling_findings.md`](docs/data_dictionary/profiling_findings.md), [`data_dictionary.md`](docs/data_dictionary/data_dictionary.md), [`star_schema.md`](docs/data_dictionary/star_schema.md) |
| Database design | [`database/schema/001_star_schema.sql`](database/schema/001_star_schema.sql) |

### Phase 3: PostgreSQL / Supabase Setup ✅

**What we did:** created the Supabase project (Tokyo region, Session pooler for IPv4), wrote scripts to connect, create the schema, seed the calendar and verify it. Row Level Security is on for every table, so the public Data API cannot read the data.

**Result:** 8 tables and a 730-day `dim_date` live in Supabase; `verify_schema` passes 32/32 checks (keys, constraints, generated flag columns).

| Area | Files / folders |
|---|---|
| SQL | [`database/schema/002_enable_rls.sql`](database/schema/002_enable_rls.sql), [`database/seeds/001_dim_date.sql`](database/seeds/001_dim_date.sql) |
| Code | [`src/utils/db.py`](src/utils/db.py), [`src/db_setup/check_connection.py`](src/db_setup/check_connection.py), [`apply_schema.py`](src/db_setup/apply_schema.py), [`verify_schema.py`](src/db_setup/verify_schema.py), [`sql_files.py`](src/db_setup/sql_files.py) |
| Tests | [`tests/test_db_setup.py`](tests/test_db_setup.py) |
| Docs | [`docs/project_phases/phase_03_supabase_setup.md`](docs/project_phases/phase_03_supabase_setup.md) |

### Phase 4: n8n Automation ✅

**What we did:** built the n8n workflow **Gmail Trigger → Parse CSV attachments → Stage file → Label processed**. A PostgreSQL function `stage_file()` detects market and file type from the file name, stores raw rows as text, and refuses files it has already seen. A migration runner tracks database changes.

**Result:** the India and USA test emails were staged automatically: 226 + 128 and 109 + 57 rows, identical to the source files, cell by cell. `verify_schema` now passes 42/42.

| Area | Files / folders |
|---|---|
| SQL | [`database/migrations/001_staging_tables.sql`](database/migrations/001_staging_tables.sql), [`002_stage_file_function.sql`](database/migrations/002_stage_file_function.sql) |
| Code | [`src/db_setup/migrate.py`](src/db_setup/migrate.py) |
| n8n | [`n8n/workflows/daily_orders_ingest.json`](n8n/workflows/daily_orders_ingest.json), [`n8n/code/parse_csv_attachments.js`](n8n/code/parse_csv_attachments.js), [`n8n/README.md`](n8n/README.md) |
| Docs | [`docs/project_phases/phase_04_n8n_automation.md`](docs/project_phases/phase_04_n8n_automation.md) |

### Phase 5: Python Data Processing ✅

**What we did:** wrote validation and cleaning functions that work on both the historical CSVs and the n8n staging rows, and a loader that fills the star schema batch by batch (all-or-nothing). Bad batches are marked `rejected` with reasons. Delivery flags are computed by PostgreSQL and by Python, and the load stops if they disagree. Order flags roll up from their lines.

**Result:**
- 13,652 orders and 24,530 lines loaded; counts and quantity totals identical to the source CSVs.
- 0 orders without lines, 0 disagreements between the Python and database flags.
- F4 handled: 93 India lines (71 orders) recalculated, with the supplied flags kept for comparison.
- Re-running the loader adds nothing.

| Area | Files / folders |
|---|---|
| SQL | [`database/migrations/003_load_log_details.sql`](database/migrations/003_load_log_details.sql) |
| Code | [`src/transformation/clean.py`](src/transformation/clean.py), [`src/ingestion/load_star_schema.py`](src/ingestion/load_star_schema.py) |
| Tests | [`tests/test_clean.py`](tests/test_clean.py) (21 tests) |
| Docs | [`docs/project_phases/phase_05_python_processing.md`](docs/project_phases/phase_05_python_processing.md) |

### Phase 6: Date & Currency ✅

**What we did:** used the calendar table from Phase 3 and fetched one USD→INR rate per order date from the Open Exchange Rates API. The App ID stays in `.env` and is sent in a request header, never in URLs or logs.

**Result:** 78 daily rates (2025-03-01 → 2025-05-17), 0 order dates without a rate, 1 USD = 84.22–87.47 INR. A second run fetches nothing.

| Area | Files / folders |
|---|---|
| Code | [`src/ingestion/load_fx_rates.py`](src/ingestion/load_fx_rates.py) |
| Tests | [`tests/test_fx_rates.py`](tests/test_fx_rates.py) (8 tests) |
| Docs | [`docs/project_phases/phase_06_date_currency.md`](docs/project_phases/phase_06_date_currency.md) |

### Phase 7: Supply Chain KPI Development ✅

**What we did:** built the five KPIs as SQL views in Supabase (overall, by market, by customer against targets, by product, by week) and again in Python from the raw CSVs, with its own flag calculation and order roll-up. A validator compares every row and column and writes the KPI report only if all match. Line KPIs count order lines; order KPIs count orders, and product views show line KPIs only.

**Result:**
- 80 of 80 KPI rows match between SQL and Python.
- Overall: On-Time 59.23 %, In-Full 52.62 %, **OTIF 28.77 %**, Line Fill Rate 65.95 %, Volume Fill Rate 96.60 %.
- All 35 customers are below their OTIF target. Report: [kpi_summary.md](reports/kpi_analysis/kpi_summary.md).

| Area | Files / folders |
|---|---|
| SQL | [`database/migrations/004_kpi_views.sql`](database/migrations/004_kpi_views.sql) |
| Code | [`src/analytics/kpis.py`](src/analytics/kpis.py), [`src/analytics/validate_kpis.py`](src/analytics/validate_kpis.py), [`src/db_setup/verify_schema.py`](src/db_setup/verify_schema.py) (test file name) |
| Tests | [`tests/test_kpis.py`](tests/test_kpis.py) (5 tests) |
| Reports | [`reports/kpi_analysis/kpi_summary.md`](reports/kpi_analysis/kpi_summary.md) |
| Docs | [`docs/project_phases/phase_07_kpis.md`](docs/project_phases/phase_07_kpis.md) |

### Phase 8: Quadratic AI Analysis ✅

**What we did:** built `v_fact_summary` (the course's fact_summary: order lines with order value in INR, undelivered value and delay days) and a **read-only** database role for Quadratic, proven to be unable to write or see staging data. Generated an answer key for the course prompts (SQL and Python must agree), connected Quadratic, and compared its answers.

**Result:**
- Quadratic matched exactly on all 7 KPIs, the top 5 India customers and In-Full by category.
- It ranked the top 5 customers wrongly and understated revenue loss (₹21.1M instead of ₹33.0M), because it valued USA orders with the INR price list. The answer key caught it.

| ![KPIs in Quadratic](docs/screenshots/quadratic/01_kpis.png) | ![Top 5 India customers](docs/screenshots/quadratic/03_top5_india_customers.png) |
|---|---|

| Area | Files / folders |
|---|---|
| SQL | [`database/migrations/005_quadratic_access.sql`](database/migrations/005_quadratic_access.sql) |
| Code | [`src/analytics/quadratic_answer_key.py`](src/analytics/quadratic_answer_key.py), [`src/analytics/validate_kpis.py`](src/analytics/validate_kpis.py) (text comparison) |
| Reports | [`reports/quadratic/answer_key.md`](reports/quadratic/answer_key.md), [`reports/quadratic/validation.md`](reports/quadratic/validation.md) |
| Screenshots | [`docs/screenshots/quadratic/`](docs/screenshots/quadratic/) (5 images) |
| Docs | [`docs/project_phases/phase_08_quadratic_ai.md`](docs/project_phases/phase_08_quadratic_ai.md) |

### Phase 9: Business Insights ✅

**What we did:** turned the validated numbers into findings and actions for management; hypotheses are labelled as such.

**Result (highlights):**
- 96.6 % of volume arrives, but only 28.77 % of orders are OTIF: shortfalls are small (about 10 % of a line) but frequent (34 % of lines).
- All 35 customers miss all three targets; India and USA perform almost the same.
- Short shipments fail more orders (43 %) than lateness (33 %); two clear customer groups (late-but-complete vs on-time-but-short) with named accounts to review.
- Categories are flat (65.9-66.2 % In-Full), lateness is 1-3 days, and weekly OTIF has been flat at 27-31 % for 12 weeks.

| Area | Files / folders |
|---|---|
| Reports | [`reports/business_insights/business_insights.md`](reports/business_insights/business_insights.md) |
| Docs | [`docs/project_phases/phase_09_business_insights.md`](docs/project_phases/phase_09_business_insights.md) |

### Phase 10: Final Documentation ✅

**What we did:** updated the README, the architecture document (system as built), phase guides and the status log; re-ran every check.

**Result:** 61 unit tests pass; `verify_schema`, `validate_kpis` and `quadratic_answer_key` pass against Supabase; no secrets or personal data in the repository.

| Area | Files / folders |
|---|---|
| Docs | [`README.md`](README.md), [`PROJECT_STATUS.md`](PROJECT_STATUS.md), [`docs/architecture/architecture.md`](docs/architecture/architecture.md), [`docs/project_phases/phase_10_final_documentation.md`](docs/project_phases/phase_10_final_documentation.md) |

---

## Data Model

Star schema designed from the profiled CSVs. See [star_schema.md](docs/data_dictionary/star_schema.md) (ER diagram and design decisions), [data_dictionary.md](docs/data_dictionary/data_dictionary.md) (every column) and the DDL in [database/schema/001_star_schema.sql](database/schema/001_star_schema.sql).

- **Fact tables:** `fact_orders_aggregate` (one row per order), `fact_order_lines` (one row per order × product)
- **Dimension tables:** `dim_customers`, `dim_products`, `dim_target_orders`, `dim_date`
- **Supporting tables:** `fx_rates` (daily USD→INR), `etl_file_loads` (load log), `stg_order_lines` and `stg_orders_aggregate` (raw rows staged by n8n)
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
├── data/
│   ├── raw/{historical,india,usa}/   # 9 source CSVs (Phase 2)
│   └── processed/                    # generated outputs (ignored)
├── database/
│   ├── schema/          # 001 star schema, 002 RLS (Phases 2-3)
│   ├── seeds/           # 001 dim_date (Phase 3)
│   └── migrations/      # 001 staging, 002 stage_file(), 003 load log, 004 KPI views, 005 Quadratic access
├── n8n/
│   ├── workflows/       # daily_orders_ingest.json (Phase 4)
│   └── code/            # parse_csv_attachments.js (Phase 4)
├── src/
│   ├── utils/           # db.py, data_quality.py
│   ├── analytics/       # profile_raw_data.py, kpis.py, validate_kpis.py, quadratic_answer_key.py
│   ├── db_setup/        # check_connection, apply_schema, migrate, verify_schema
│   ├── transformation/  # clean.py (Phase 5)
│   └── ingestion/       # load_star_schema.py (Phase 5), load_fx_rates.py (Phase 6)
├── tests/               # 61 unit tests
├── reports/
│   ├── kpi_analysis/      # kpi_summary.md (Phase 7)
│   ├── quadratic/         # answer_key.md, validation.md (Phase 8)
│   └── business_insights/ # business_insights.md (Phase 9)
├── notebooks/           # exploratory notebooks
├── docs/
│   ├── architecture/
│   ├── data_dictionary/
│   ├── project_phases/  # phase guides
│   └── screenshots/quadratic/  # Quadratic results (Phase 8)
├── .env.example         # required environment variables (no real values)
├── requirements.txt
└── PROJECT_STATUS.md
```

## Getting Started

**Prerequisites:** Python 3.10+, Git, a Supabase account, Node.js 24+ for n8n, and an Open Exchange Rates App ID (free plan).

```bash
git clone https://github.com/ritaja2003/ai-powered-supply-chain-analytics.git
cd ai-powered-supply-chain-analytics

python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env   # then fill in your own values; .env is never committed
```

### Run in phase order

```bash
# Phase 2: profiling and tests
python -m src.analytics.profile_raw_data   # writes docs/data_dictionary/profiling_report.md
python -m pytest                           # all unit tests

# Phases 3-4: database
python -m src.db_setup.check_connection    # can Python reach Supabase?
python -m src.db_setup.apply_schema        # tables + calendar (one transaction)
python -m src.db_setup.migrate             # staging tables, stage_file(), load log
python -m src.db_setup.verify_schema       # keys, constraints, flag logic, staging

# Phase 4: n8n (separate terminal)
npm install -g n8n
n8n start                                  # then import n8n/workflows/daily_orders_ingest.json

# Phase 5: validate and load the star schema
python -m src.ingestion.load_star_schema --dry-run
python -m src.ingestion.load_star_schema

# Phase 6: exchange rates
python -m src.ingestion.load_fx_rates

# Phase 7: KPIs (SQL vs Python) + report
python -m src.analytics.validate_kpis

# Phase 8: answer key for the Quadratic prompts (SQL vs Python)
python -m src.analytics.quadratic_answer_key
```

Step-by-step guides: [Phase 3](docs/project_phases/phase_03_supabase_setup.md) · [Phase 4](docs/project_phases/phase_04_n8n_automation.md) · [Phase 5](docs/project_phases/phase_05_python_processing.md) · [Phase 6](docs/project_phases/phase_06_date_currency.md) · [Phase 7](docs/project_phases/phase_07_kpis.md) · [Phase 8](docs/project_phases/phase_08_quadratic_ai.md) · [Phase 9](docs/project_phases/phase_09_business_insights.md) · [Phase 10](docs/project_phases/phase_10_final_documentation.md)

## Security

No credentials are stored in this repository. All secrets (database password, API keys) are loaded from a local `.env` file, which is excluded by `.gitignore`; Gmail access is an OAuth credential stored inside n8n. Quadratic connects with its own read-only database login whose password is not stored here. See [.env.example](.env.example) for the required variables.
