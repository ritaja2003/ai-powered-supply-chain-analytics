# Project Status: AI-Powered Supply Chain Analytics Platform

_Last updated: 2026-12-16_

> **Resuming work?** Read this file and [README.md](README.md) first, then continue from **Next Recommended Action**.

## Project Overview

An automated pipeline: Gmail → n8n → PostgreSQL (Supabase) → Python/Pandas → KPI layer → Quadratic AI → business insights. It covers the India and USA sales data of a Gujarat-based organic food manufacturer.

- **Local path:** `D:\AI-Supply-Chain-Analytics`
- **GitHub:** https://github.com/ritaja2003/ai-powered-supply-chain-analytics (public, branch `main`)

## Current Phase

**✅ Project complete (2026-12-16).** All 10 phases done. Phase 8: Quadratic connected read-only and checked against the answer key (KPIs exact; it valued USA orders with INR prices until checked). Phase 9: `reports/business_insights/business_insights.md`. Phase 10: final docs.

**Phase 7: KPIs ✅ complete.** KPI views in Supabase match an independent Python calculation from the raw CSVs on all 80 rows. Overall OTIF 28.77 %, Line Fill Rate 65.95 %, Volume Fill Rate 96.60 %; all 35 customers below OTIF target. Next: **Phase 8, Quadratic AI**. Guide: `docs/project_phases/phase_07_kpis.md`, report: `reports/kpi_analysis/kpi_summary.md`.

**Phase 6: Date & Currency ✅ complete.** 78 daily USD→INR rates (Open Exchange Rates) cover every order date; range 84.22–87.47. Next: **Phase 7, KPIs** (Python + SQL). Guide: `docs/project_phases/phase_06_date_currency.md`.

**Phase 5: Python Data Processing ✅ complete.** Star schema loaded and verified: 13,652 orders and 24,530 lines (historical + India/USA daily), totals identical to the source CSVs; Python and PostgreSQL flag calculations agree. Next: **Phase 6, Date & Currency**. Guide: `docs/project_phases/phase_05_python_processing.md`.

Reference material, kept locally and **not committed** because it is course content: `C:\Users\Admin\Downloads\end-to-end-supply-chain-analytics-project-using-ai-tools-quadratic-n8n\` contains setup PDFs (n8n local host, Supabase, Gmail OAuth), `Supply_Chain_Concepts.pdf`, `SC_Concepts_Example.xlsx`, `Quadratic_Excerises.pdf` and `Required_Prompts.pdf`.

## Phase Tracker

| # | Phase | Status |
|---|---|---|
| 1 | Project Initialization | ✅ Complete |
| 2 | Dataset Exploration | ✅ Complete |
| 3 | PostgreSQL / Supabase Setup | ✅ Complete |
| 4 | n8n Automation | ✅ Complete |
| 5 | Python Data Processing | ✅ Complete |
| 6 | Date & Currency | ✅ Complete |
| 7 | Supply Chain KPI Development | ✅ Complete |
| 8 | Quadratic AI Analysis | ✅ Complete |
| 9 | Business Insights | ✅ Complete |
| 10 | Final Documentation | ✅ Complete |

## Completed Milestones

### Phase 1
- [x] Environment check: Git 2.43.0, Python 3.12.7, pip 24.2 available
- [x] Project folder structure created
- [x] README.md, PROJECT_STATUS.md, architecture doc, phase-1 notes
- [x] .gitignore, .gitattributes, .env.example, requirements.txt
- [x] Ignore rules tested (`.env` and data CSVs ignored, `.env.example` tracked)
- [x] Git repository initialized on `main` with the initial commit
- [x] Public GitHub repo created via the GitHub web UI
- [x] Remote `origin` connected and `main` pushed. Local and remote are at the same commit.

### Phase 2
- [x] Dataset obtained from the tutorial's `Dataset.zip`. The Kaggle "AtliQ Mart" dataset was considered but rejected because it is India-only.
- [x] 9 CSVs copied into `data/raw/historical/`, `data/raw/india/` and `data/raw/usa/`. All 9 are byte-identical to the source and committed to Git.
- [x] Reusable data-quality module (`src/utils/data_quality.py`) with 10 passing unit tests
- [x] Profiler run on all 9 files. Report: `docs/data_dictionary/profiling_report.md`
- [x] Relationships verified (all foreign keys valid, aggregate ↔ order lines consistent)
- [x] Findings and design implications written: `docs/data_dictionary/profiling_findings.md`
- [x] F4 decided: delivery flags are recalculated from dates and quantities; supplied flags kept as `src_*`
- [x] Data dictionary: `docs/data_dictionary/data_dictionary.md`
- [x] Star schema design, ER diagram and decisions D1–D12: `docs/data_dictionary/star_schema.md`
- [x] DDL draft: `database/schema/001_star_schema.sql` (not executed yet: no local PostgreSQL; runs in Phase 3)
- [x] Schema assumptions re-checked on the CSVs (line customer/date = order header, every order has lines, agreed ≥ placement date)

### Phase 3
- [x] DB connection helper `src/utils/db.py` (settings from `.env`, placeholder detection, password never printed)
- [x] `002_enable_rls.sql` (blocks Supabase's public API) and `seeds/001_dim_date.sql` (730 days)
- [x] Setup scripts: `check_connection`, `apply_schema` (one transaction, refuses to overwrite), `verify_schema` (structure + behaviour, test rows rolled back)
- [x] `tests/test_db_setup.py`: 12 offline tests; 22/22 total pass
- [x] `psycopg2-binary` 2.9.13 installed (already in requirements.txt)
- [x] Phase 3 guide: `docs/project_phases/phase_03_supabase_setup.md`

- [x] Supabase project created by the user (Tokyo, PostgreSQL 17.12); `.env` filled in locally, git-ignored
- [x] `check_connection`: connected through the Session pooler (2026-12-16)
- [x] `apply_schema`: 8 tables, RLS and 730 `dim_date` rows created in one transaction
- [x] `verify_schema`: 32/32 checks passed (tables, PKs, RLS, 8 FKs, generated flags, calendar, F4 flag logic, CHECK and FK rejections); test rows rolled back and confirmed gone

### Phase 4
- [x] Design: n8n stages raw rows, Python cleans (Phase 5); all load logic in the SQL function `stage_file()`
- [x] Node.js upgraded 20.11.1 → 24.22.3 (n8n needs Node ≥ 24; user chose this over Docker / n8n Cloud)
- [x] Migration runner `src/db_setup/migrate.py` (one transaction per file, `schema_migrations` with checksums)
- [x] Migration 001: `stg_order_lines`, `stg_orders_aggregate` (TEXT, RLS), `etl_file_loads` statuses `staged`/`rejected` + `gmail_message_id`
- [x] Migration 002: `stage_file()` (file-type detection, duplicate check, header renaming, insert; one transaction)
- [x] Both migrations applied to Supabase; re-run is a no-op; `verify_schema` 42/42 (incl. staging a real India file, duplicate, bad name; rolled back, 0 rows left)
- [x] n8n Code node parser `n8n/code/parse_csv_attachments.js`: output identical to Python `csv` on all 4 daily files
- [x] 26/26 offline tests pass

## Phase 4 setup log

- [x] n8n 2.50.14 installed (`npm install -g n8n`, 13 min) and started at http://localhost:5678
- [x] n8n owner account created (local)
- [x] Gmail OAuth2 credential connected (Google Cloud project `supply-chain-n8n-517912`, testing mode)
- [x] Postgres credential connected (Session pooler, SSL require, "Ignore SSL Issues" on; see Known Issues)
- [x] Workflow "Daily orders ingest" imported from `n8n/workflows/daily_orders_ingest.json`; credentials and `processed` label attached
- [x] **India test email processed end to end (2026-12-16, n8n execution 3, 4.1 s):** 226 order lines + 128 orders staged, both files `staged` in `etl_file_loads` with the Gmail message id. Staged values compared cell by cell with the source CSVs: identical.
- [x] **USA test email processed:** 109 order lines + 57 orders staged, identical to the source CSVs; India counts unchanged
- Optional, not done (user decision): duplicate check through n8n (already proven by `verify_schema` on the same `stage_file()`), and publishing the workflow for automatic polling
- [x] Workflow definition in Git: `n8n/workflows/daily_orders_ingest.json` (template without credentials; the live copy adds credential references and the label id)

## Pending Milestones (Phase 5)

- [x] Phase 5: `clean.py` (21 tests) + `load_star_schema.py`; migration 003; all 9 files loaded and verified

## Pending Milestones (Phase 6)

- [x] 78 USD→INR rates in `fx_rates` (`load_fx_rates.py`, 8 tests); 0 order dates without a rate

## Pending Milestones (Phase 7)

- [x] KPI views (migration 004) + `kpis.py` + `validate_kpis.py`; 80/80 rows match; report generated

## Pending Milestones (Phase 8)

- [x] Migration 005 (`v_fact_summary`, `kpi_reader`), answer key (SQL = Python), Quadratic connected as `quadratic_reader`, validation + screenshots

## Phases 9-10

- [x] Business insights report
- [x] Final documentation: README, architecture, phase guides 8-10

## Blockers

- None.

## Files Created / Modified

| File | Purpose |
|---|---|
| `README.md` | Public project overview |
| `PROJECT_STATUS.md` | This progress tracker |
| `docs/architecture/architecture.md` | Architecture and design decisions |
| `docs/project_phases/phase_01_initialization.md` | Phase 1 notes |
| `data/README.md` | Data layout, file inventory, rules |
| `n8n/README.md` | n8n workflow folder conventions |
| `.gitignore` | Keeps secrets, data files and build artifacts out of Git |
| `.gitattributes` | Keeps line endings consistent (LF), and keeps raw data byte-identical |
| `.env.example` | Template for required environment variables |
| `requirements.txt` | Python dependencies |
| `pytest.ini` | Test configuration (lets tests import `src`) |
| `src/utils/data_quality.py` | Reusable data-quality checks (profiling now, ingestion validation later) |
| `src/analytics/profile_raw_data.py` | Profiles all raw CSVs and writes the report |
| `tests/test_data_quality.py` | Unit tests for the data-quality checks |
| `docs/data_dictionary/profiling_report.md` | Generated profiling evidence (do not edit by hand) |
| `docs/data_dictionary/profiling_findings.md` | Interpretation, design implications, decisions |
| `docs/data_dictionary/data_dictionary.md` | Every source and target column, with types and rules |
| `docs/data_dictionary/star_schema.md` | ER diagram, grain, design decisions, constraints |
| `database/schema/001_star_schema.sql` | DDL for the star schema |
| `database/schema/002_enable_rls.sql` | Row-level security on every table |
| `database/seeds/001_dim_date.sql` | Calendar rows 2025-01-01 → 2026-12-31 |
| `src/utils/db.py` | Connection settings and engine |
| `src/db_setup/` | `check_connection`, `apply_schema`, `verify_schema`, `sql_files` |
| `tests/test_db_setup.py` | Offline tests for the DB setup code |
| `docs/project_phases/phase_03_supabase_setup.md` | Phase 3 guide and steps |
| `database/migrations/001_staging_tables.sql` | Staging tables and `etl_file_loads` status changes |
| `database/migrations/002_stage_file_function.sql` | `stage_file()` entry point for n8n |
| `src/db_setup/migrate.py` | Applies pending migrations |
| `n8n/code/parse_csv_attachments.js` | n8n Code node: CSV attachments → JSON rows |
| `docs/project_phases/phase_04_n8n_automation.md` | Phase 4 guide and steps |
| `src/transformation/clean.py`, `src/ingestion/load_star_schema.py` | Phase 5 validation and loader |
| `src/ingestion/load_fx_rates.py` | Phase 6 exchange rates |
| `database/migrations/003`-`005` | Load log details, KPI views, Quadratic access |
| `src/analytics/kpis.py`, `validate_kpis.py`, `quadratic_answer_key.py` | Phase 7-8 KPIs, cross-validation, answer key |
| `reports/kpi_analysis/`, `reports/quadratic/`, `reports/business_insights/` | Generated and written reports |
| `docs/screenshots/quadratic/` | Quadratic result screenshots |
| `docs/project_phases/phase_05`-`phase_10` | Phase guides |

## Component Status

| Component | Status |
|---|---|
| GitHub repository | ✅ Connected and pushed |
| Database (Supabase) | ✅ Live: star schema loaded (13,652 orders, 24,530 lines), 78 FX rates, KPI views, `v_fact_summary`, read-only role; migrations 001-005; `verify_schema` passes. |
| n8n workflow | ✅ Built and tested end to end with India (226/128) and USA (109/57) emails; identical to source. Run manually (not published). |
| Python implementation | ✅ Validation, loaders, FX, KPIs, answer key. 61/61 tests pass. |
| KPI validation | ✅ SQL = Python on 80/80 rows |
| Quadratic AI | ✅ Connected read-only; answers validated |

## GitHub Commit History

| Commit | Description |
|---|---|
| `6fd69ab` | chore: initialize project structure and documentation |
| `ef42c9e` | docs: mark Phase 1 complete and record GitHub setup |
| `56a0d62` | docs: add dataset layout and record Phase 2 data intake |
| `04cb5f6` | data: commit raw source CSVs for reproducibility |
| `c03bb8b` | feat: add data-quality checks and raw data profiler |
| `e84584f` | docs: add data dictionary and star schema design; complete Phase 2 |
| `c0f62d7` | docs: record Phase 2 commits in PROJECT_STATUS |
| `749c450` | feat: add Supabase setup scripts, RLS and dim_date seed (Phase 3) |
| `17d4dbf` | docs: record Supabase project region and creation settings |
| `14dc83d` | docs: Phase 3 complete - schema live in Supabase, 32/32 checks pass |
| `d7fd590` | feat: add staging tables, stage_file() and migration runner (Phase 4) |
| `2713083` | docs: record n8n 2.50.14 install and startup notes |
| `3d5137e` | docs: record n8n credentials setup and SSL note |
| `4667642` | feat: add n8n workflow template and link Code node items to emails |
| `adc6d88` | docs: record successful India ingestion test through n8n |
| `0309cb1` | docs: Phase 4 complete - India and USA emails ingested via n8n |
| `398cf08` | feat: Phase 5 - validate and load the star schema |
| `12395e2` | feat: add Open Exchange Rates loader for daily USD-INR rates (Phase 6) |
| `b6499c0` | docs: Phase 6 complete - 78 daily USD-INR rates loaded |
| `a3cce78` | docs: restructure README with phase-by-phase build journey |
| `72ec3bd` | feat: Phase 7 - KPI views and Python cross-validation |
| `bf6ab56` | feat: Quadratic access - fact summary view, read-only role, answer key (Phase 8) |

Workflow: every commit is pushed to GitHub straight away (user's standing instruction, 2026-12-16).

## Known Issues

- **Data:** India daily file: `On Time` flag contradicts the dates on 93/226 lines (finding F4). Handled: flags are recalculated.
- **Data:** daily files contain actual delivery dates after the file date. The data is simulated (finding F5).
- The Supabase database password was pasted into the chat on 2026-12-16. The user chose to keep it; resetting it is recommended (Project Settings → Database), followed by updating `.env`.
- **n8n via npm is a maintenance line:** at startup n8n 2.50.14 reports that the npm package is deprecated since v3 and the 2.x line only gets security fixes; n8n recommends Docker. It works for this project. Moving to Docker later only needs a workflow export/import.
- npm 11 skipped install scripts for 13 n8n dependencies (e.g. `sqlite3`, `isolated-vm`). n8n still started and its SQLite database works. Revisit only if a node fails.
- n8n's Python task runner is unavailable (no virtual environment). Not needed: the Code node uses JavaScript.
- **n8n Postgres credential skips certificate verification** ("Ignore SSL Issues" on): with it off, n8n reports "The SSL certificate is not trusted" because Supabase uses its own CA. Traffic is still encrypted. Hardening: download Supabase's CA certificate (Project Settings → Database → SSL Configuration), paste it into the credential's **CA Certificate** field, then turn the option off.
- Google OAuth app is in **testing mode**: the Gmail authorization expires every 7 days; reconnect the credential in n8n when it does.
- A duplicate empty Google Cloud project `ornate-reef-517912-i3` (also named supply-chain-n8n) was created by mistake on 2026-12-16. It can be shut down (IAM & Admin → Settings).
- The Google OAuth Client Secret was briefly visible in a screenshot during setup (stored only in n8n). Optional: rotate it in Google Cloud and update the n8n credential.
- **Quadratic** valued USA orders with the INR price list until checked (see `reports/quadratic/validation.md`). Prompts 5 and 7 were run but not captured as screenshots.
- GitHub CLI (`gh`) is not installed. It isn't needed for now, because Git pushes over HTTPS with saved credentials.
- Git's credential helper is set to `store`, which saves your GitHub credential as plain text in your user profile. Switching to Git Credential Manager is recommended (see Phase 1 notes).

## Decisions Log

| Date | Decision | Reason |
|---|---|---|
| 2026-12-15 | ~~Raw/processed CSV files are git-ignored by default~~ (superseded below) | Avoid committing business data until it had been inspected |
| 2026-12-15 | `.gitkeep` files are used for empty folders | Git does not track empty directories. They will be removed as real files are added. |
| 2026-12-15 | Repo created through the GitHub web UI instead of `gh` | `gh` was not installed. It was created empty (no README/license) to avoid history conflicts with the local commit. |
| 2026-12-15 | Project moved to `D:\AI-Supply-Chain-Analytics` | Permanent location, chosen by the user |
| 2026-12-15 | Added `data/raw/historical/` for the bulk-load files | Dataset has two kinds of files: a historical bulk load (India + USA combined) and daily per-region email files. Raw file names are kept unchanged. |
| 2026-12-15 | Profiling checks live in `src/utils/data_quality.py`, separate from the runner script | Phase 4/5 will reuse the same checks to validate each incoming file |
| 2026-12-15 | F4: delivery flags recalculated from dates and quantities (generated columns in `fact_order_lines`); supplied flags kept as `src_*` | Dates and quantities are the evidence; the rule gives identical results on all historical lines |
| 2026-12-15 | Natural source IDs as primary keys, no surrogate keys | IDs are unique and stable; no attribute history in the data (D4) |
| 2026-12-16 | n8n only stages raw rows; Python validates and loads (Phase 5) | Validation rules stay in one tested place; raw files are kept for re-processing |
| 2026-12-16 | Load logic in SQL function `stage_file()`, not in n8n nodes | One transaction per file, idempotent by file name, version controlled, testable from Python |
| 2026-12-16 | Schema changes after the baseline go through numbered migrations | The database is live; each change applies once and is recorded with a checksum |
| 2026-12-16 | Run n8n locally on Node.js 24 (user's choice) | Latest n8n requires Node ≥ 24; alternatives were Docker or n8n Cloud |
| 2026-12-16 | Supabase project `supply-chain-analytics` created in Tokyo (`ap-northeast-1`), Postgres (not OrioleDB), Data API off, auto-RLS on | Region default was kept; Mumbai was recommended but only affects latency, not code. Batch loads and reports don't need low latency. |
| 2026-12-16 | Connect through Supabase's Session pooler | The direct connection host needs IPv6; the pooler works on IPv4 networks |
| 2026-12-16 | RLS on every table with no policies | Supabase exposes `public` tables via its REST API; RLS blocks that, while the `postgres` user (pipeline) bypasses it |
| 2026-12-16 | Schema applied by a Python script in one transaction, not pasted into the SQL editor | Reproducible, all-or-nothing, refuses to overwrite existing tables |
| 2026-12-16 | Quadratic gets its own read-only login (`kpi_reader` group, RLS read policies) | An AI tool must never be able to change data; password set by the user only |
| 2026-12-16 | Screenshots committed with the account name cropped out | No personal information in the repository |
| 2026-12-15 | Raw dataset CSVs are committed (user choice; replaces the earlier ignore-by-default rule) | Lets anyone reproduce the project from a clone. Small (~2.4 MB). Course credited in `data/README.md`. `data/raw/** -text` keeps the bytes unchanged. Processed outputs stay ignored. |

## Next Recommended Action

Project complete. Optional follow-ups:
1. Reset the Supabase database password (it was pasted into the chat once), then update `.env` and the n8n credential.
2. Hardening: Supabase CA certificate in n8n, rotate the Google client secret, shut down the duplicate Google Cloud project.
3. Publish the n8n workflow for automatic polling, and schedule `load_star_schema` after each email.
