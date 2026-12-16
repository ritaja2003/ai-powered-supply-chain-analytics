# Phase 3: PostgreSQL / Supabase Setup

## What we're building and why

The star schema designed in Phase 2 becomes a real PostgreSQL database hosted on **Supabase**. It is the single source of truth: n8n loads into it (Phase 4), Python reads and writes it (Phases 5–6), and the KPIs and Quadratic query it (Phases 7–8).

**Why Supabase?** It is managed PostgreSQL with a free tier, a web SQL editor and a table viewer, so there's no database server to install or maintain. Underneath it is standard PostgreSQL, so everything we write is portable.

**Expected output:** 8 tables with keys, constraints and row-level security, `dim_date` filled with 730 days, and an automated check proving the database enforces the design.

## What's in the repo

| File | Purpose |
|---|---|
| `database/schema/001_star_schema.sql` | Tables, keys, constraints, generated flag columns, indexes |
| `database/schema/002_enable_rls.sql` | Turns on row-level security, so Supabase's public API can't read or write the tables |
| `database/seeds/001_dim_date.sql` | Fills the calendar table (2025-01-01 → 2026-12-31) |
| `src/utils/db.py` | Reads DB settings from `.env`, validates them, creates the connection. Never prints the password. |
| `src/db_setup/check_connection.py` | Step 1: can Python reach the database? |
| `src/db_setup/apply_schema.py` | Step 2: runs all SQL files in one transaction (all or nothing). Refuses to run if the tables already exist. |
| `src/db_setup/verify_schema.py` | Step 3: checks structure and behaviour, using test rows that are always rolled back |
| `tests/test_db_setup.py` | 12 tests that need no database (settings validation, password masking, SQL file checks) |

## Steps

### 1. Create the Supabase project (you do this, in the browser)

1. Sign in at https://supabase.com/dashboard and click **New project**.
2. **Name:** `supply-chain-analytics` (any name works).
3. **Database password:** click **Generate a password** and save it in your password manager. You'll need it once, for `.env`. Never paste it into chat, code or docs.
4. **Region:** a South Asia (Mumbai) region if offered. It's closest to the Gujarat business, which means lower latency. (This project ended up in Tokyo, `ap-northeast-1`. That's fine: the region only affects latency, and it can't be changed after creation.)
5. **Data access:** untick **Enable Data API** (we connect directly to PostgreSQL), and tick **Enable RLS on new tables automatically**. **Postgres type:** standard Postgres, not OrioleDB (beta).
6. **Plan:** Free. Click **Create new project** and wait about 2 minutes until it's ready.

> A free project pauses after a period of inactivity. If a connection later fails, check the dashboard and click **Restore** if needed.

### 2. Put the connection details in `.env` (you do this, locally)

1. In the Supabase dashboard, click **Connect** (top of the project page) and choose **Session pooler**. It works on IPv4 networks; the "Direct connection" needs IPv6, which many home networks don't have.
2. In the project folder, copy the template:
   ```powershell
   Copy-Item .env.example .env
   ```
3. Open `.env` in Cursor and fill in `SUPABASE_DB_HOST`, `SUPABASE_DB_PORT`, `SUPABASE_DB_USER` (looks like `postgres.<project-ref>`) and `SUPABASE_DB_PASSWORD`. Leave `SUPABASE_DB_NAME=postgres` and `SUPABASE_DB_SSLMODE=require`.
4. `.env` is git-ignored, so it never reaches GitHub. Check with `git status`: `.env` must **not** appear.

### 3. Test the connection

```powershell
python -m src.db_setup.check_connection
```
Expected: `Connected.`, the PostgreSQL version, and `Tables in public schema (0): (none yet)`.

### 4. Create the schema

```powershell
python -m src.db_setup.apply_schema --dry-run
python -m src.db_setup.apply_schema
```
The dry run lists the 3 SQL files and 8 tables without touching the database.

### 5. Verify

```powershell
python -m src.db_setup.verify_schema
```
Expected: every line `PASS`, ending in `All checks passed.` The behaviour checks prove that:
- a late, short delivery is flagged `false` even when the supplied flag says `true` (finding F4)
- a quantity of 0 and an unknown product are rejected
- no test rows are left behind

Then look at the tables in Supabase → **Table Editor**. Supabase's **Security Advisor** should report no tables with RLS disabled.

## Security notes
- The database password lives only in the Supabase dashboard, your password manager and the git-ignored `.env`.
- Python connects as the `postgres` database user over SSL (`sslmode=require`). That user bypasses RLS; the public API keys can't read anything.
- No Supabase API keys are needed for this project, because we connect directly to PostgreSQL.

## Status
✅ Complete, 2026-12-16.
- [x] SQL, scripts and offline tests written (22/22 tests pass)
- [x] Supabase project created by the user: Tokyo `ap-northeast-1`, PostgreSQL 17.12
- [x] `.env` filled in by the user (git-ignored)
- [x] `check_connection`: connected through the Session pooler
- [x] `apply_schema`: all 3 SQL files ran in one transaction
- [x] `verify_schema`: **32/32 checks passed**. Afterwards all fact/dimension tables had 0 rows (test data rolled back) and `dim_date` had 730 rows.
