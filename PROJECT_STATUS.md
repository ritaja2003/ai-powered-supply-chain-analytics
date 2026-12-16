# Project Status: AI-Powered Supply Chain Analytics Platform

_Last updated: 2026-12-16_

> **Resuming work?** Read this file and [README.md](README.md) first, then continue from **Next Recommended Action**.

## Project Overview

An automated pipeline: Gmail → n8n → PostgreSQL (Supabase) → Python/Pandas → KPI layer → Quadratic AI → business insights. It covers the India and USA sales data of a Gujarat-based organic food manufacturer.

- **Local path:** `D:\AI-Supply-Chain-Analytics`
- **GitHub:** https://github.com/ritaja2003/ai-powered-supply-chain-analytics (public, branch `main`)

## Current Phase

**Phase 3: PostgreSQL / Supabase Setup ✅ complete.** The star schema is live in Supabase and passed all 32 verification checks. Next: **Phase 4, n8n Automation**.

Reference material, kept locally and **not committed** because it is course content: `C:\Users\Admin\Downloads\end-to-end-supply-chain-analytics-project-using-ai-tools-quadratic-n8n\` contains setup PDFs (n8n local host, Supabase, Gmail OAuth), `Supply_Chain_Concepts.pdf`, `SC_Concepts_Example.xlsx`, `Quadratic_Excerises.pdf` and `Required_Prompts.pdf`.

## Phase Tracker

| # | Phase | Status |
|---|---|---|
| 1 | Project Initialization | ✅ Complete |
| 2 | Dataset Exploration | ✅ Complete |
| 3 | PostgreSQL / Supabase Setup | ✅ Complete |
| 4 | n8n Automation | ⚪ Pending |
| 5 | Python Data Processing | ⚪ Pending |
| 6 | Date & Currency Transformation | ⚪ Pending |
| 7 | Supply Chain KPI Development | ⚪ Pending |
| 8 | Quadratic AI Analysis | ⚪ Pending |
| 9 | Business Insights | ⚪ Pending |
| 10 | Final Documentation | ⚪ Pending |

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

## Pending Milestones (Phase 4)

- [ ] Plan the n8n workflow (Gmail trigger → attachment → validation → load)
- [ ] Load the historical CSVs into the star schema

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

## Component Status

| Component | Status |
|---|---|
| GitHub repository | ✅ Connected and pushed |
| Database (Supabase) | ✅ Live: 8 tables, RLS on, `dim_date` loaded, verified 32/32. Fact and dimension tables still empty. |
| n8n workflow | Not created |
| Python implementation | Data-quality module, profiler and DB setup scripts done. 22/22 tests pass. |
| KPI validation | Not started |
| Quadratic AI | Not connected |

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

Workflow: every commit is pushed to GitHub straight away (user's standing instruction, 2026-12-16).

## Known Issues

- **Data:** India daily file: `On Time` flag contradicts the dates on 93/226 lines (finding F4). Handled: flags are recalculated.
- **Data:** daily files contain actual delivery dates after the file date. The data is simulated (finding F5).
- The Supabase database password was pasted into the chat on 2026-12-16. The user chose to keep it; resetting it is recommended (Project Settings → Database), followed by updating `.env`.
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
| 2026-12-16 | Supabase project `supply-chain-analytics` created in Tokyo (`ap-northeast-1`), Postgres (not OrioleDB), Data API off, auto-RLS on | Region default was kept; Mumbai was recommended but only affects latency, not code. Batch loads and reports don't need low latency. |
| 2026-12-16 | Connect through Supabase's Session pooler | The direct connection host needs IPv6; the pooler works on IPv4 networks |
| 2026-12-16 | RLS on every table with no policies | Supabase exposes `public` tables via its REST API; RLS blocks that, while the `postgres` user (pipeline) bypasses it |
| 2026-12-16 | Schema applied by a Python script in one transaction, not pasted into the SQL editor | Reproducible, all-or-nothing, refuses to overwrite existing tables |
| 2026-12-15 | Raw dataset CSVs are committed (user choice; replaces the earlier ignore-by-default rule) | Lets anyone reproduce the project from a clone. Small (~2.4 MB). Course credited in `data/README.md`. `data/raw/** -text` keeps the bytes unchanged. Processed outputs stay ignored. |

## Next Recommended Action

1. Start Phase 4 (n8n Automation): explain the workflow design, then set up n8n.
2. Consider resetting the Supabase database password: it was pasted into the chat once (then update `.env`).
