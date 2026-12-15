# Project Status: AI-Powered Supply Chain Analytics Platform

_Last updated: 2026-12-15_

> **Resuming work?** Read this file and [README.md](README.md) first, then continue from **Next Recommended Action**.

## Project Overview

An automated pipeline: Gmail → n8n → PostgreSQL (Supabase) → Python/Pandas → KPI layer → Quadratic AI → business insights. It covers the India and USA sales data of a Gujarat-based organic food manufacturer.

- **Local path:** `D:\AI-Supply-Chain-Analytics`
- **GitHub:** https://github.com/ritaja2003/ai-powered-supply-chain-analytics (public, branch `main`)

## Current Phase

**Phase 2: Dataset Exploration 🟡 in progress.** Raw data is in place, and profiling is next.

Reference material, kept locally and **not committed** because it is course content: `C:\Users\Admin\Downloads\end-to-end-supply-chain-analytics-project-using-ai-tools-quadratic-n8n\` contains setup PDFs (n8n local host, Supabase, Gmail OAuth), `Supply_Chain_Concepts.pdf`, `SC_Concepts_Example.xlsx`, `Quadratic_Excerises.pdf` and `Required_Prompts.pdf`.

## Phase Tracker

| # | Phase | Status |
|---|---|---|
| 1 | Project Initialization | ✅ Complete |
| 2 | Dataset Exploration | 🟡 In progress |
| 3 | PostgreSQL / Supabase Setup | ⚪ Pending |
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

### Phase 2 (in progress)
- [x] Dataset obtained from the tutorial's `Dataset.zip`. The Kaggle "AtliQ Mart" dataset was considered but rejected because it is India-only.
- [x] 9 CSVs copied into `data/raw/historical/`, `data/raw/india/` and `data/raw/usa/`. All 9 are byte-identical to the source and committed to Git.

## Pending Milestones (Phase 2)

- [ ] Profile columns, data types, nulls and duplicates
- [ ] Map relationships between tables
- [ ] Write the data dictionary
- [ ] Design the star schema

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

## Component Status

| Component | Status |
|---|---|
| GitHub repository | ✅ Connected and pushed |
| Database (Supabase) | Not created |
| n8n workflow | Not created |
| Python implementation | Not started |
| KPI validation | Not started |
| Quadratic AI | Not connected |

## GitHub Commit History

| Commit | Description |
|---|---|
| `6fd69ab` | chore: initialize project structure and documentation |
| `ef42c9e` | docs: mark Phase 1 complete and record GitHub setup |

## Known Issues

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
| 2026-12-15 | Raw dataset CSVs are committed (user choice; replaces the earlier ignore-by-default rule) | Lets anyone reproduce the project from a clone. Small (~2.4 MB). Course credited in `data/README.md`. `data/raw/** -text` keeps the bytes unchanged. Processed outputs stay ignored. |

## Next Recommended Action

Continue **Phase 2**: profile every CSV with Pandas (types, nulls, duplicates, key relationships), write the data dictionary, and design the star schema.
