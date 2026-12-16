# Phase 4: n8n Automation

## What we're building and why

Each day the India and USA teams email that day's order CSVs (an order-lines file and an aggregate file). This phase makes **n8n** pick those emails up from Gmail and put every row into Supabase automatically, with no manual downloads.

**Why n8n:** a visual automation tool with ready-made Gmail and PostgreSQL connections. It handles OAuth sign-in, polling, retries and execution history for us.

**Expected output:** sending a test email with the daily CSVs results, within a minute or two, in their rows sitting in the staging tables and the files logged in `etl_file_loads`. Re-sending the same files loads nothing new.

## Design

```
Gmail Trigger (new email with CSV attachments)
   → Code node "Parse CSV attachments"   one item per CSV: file name + rows as JSON
   → Postgres node "Stage file"          SELECT * FROM stage_file(file, rows, message id)
   → Gmail node "Label processed"        so the email is never picked up again
                     ↓
   stg_order_lines / stg_orders_aggregate (raw text)  +  etl_file_loads (status 'staged')
                     ↓
   Phase 5: Python validates staged rows and loads the star schema
```

| Decision | Why |
|---|---|
| **n8n stores, Python cleans.** Staging tables keep each file exactly as received (all text). | Validation rules live once, in tested Python (`src/utils/data_quality.py`), not copied into untestable n8n nodes. Raw data is never lost, and a bad file can be inspected and re-processed. |
| **All load logic is in one SQL function, `stage_file()`** (migration 002). | One call per file does: file-type detection, duplicate check, header renaming, insert, all in **one transaction**. It's version controlled and tested from Python (`verify_schema`). The n8n workflow stays 4 nodes. |
| **Duplicates are detected by file name** (primary key of `etl_file_loads`). | Re-sent emails, re-run executions or a second label rule can't double-count orders. |
| **Migrations** (`database/migrations/`, applied by `python -m src.db_setup.migrate`). | The database already exists, so changes are applied as numbered files, each once, tracked in `schema_migrations` with a checksum. |
| **n8n runs locally on Node.js 24** (user's choice). | n8n requires Node ≥ 24; Node 20 was upgraded via winget. Docker and n8n Cloud were the alternatives. |

## Files

| File | Purpose |
|---|---|
| `database/migrations/001_staging_tables.sql` | `stg_order_lines`, `stg_orders_aggregate` (all TEXT), RLS; adds `staged` / `rejected` statuses and `gmail_message_id` to `etl_file_loads` |
| `database/migrations/002_stage_file_function.sql` | `stage_file(file_name, rows jsonb, gmail_message_id)` |
| `src/db_setup/migrate.py` | Applies pending migrations, one transaction each, refuses edited ones |
| `n8n/code/parse_csv_attachments.js` | Code for the n8n Code node (CSV → JSON rows). Checked against Python's `csv` module on all 4 daily files. |
| `n8n/workflows/` | The exported workflow JSON, once built and tested |

## Steps

### 1. Start n8n (local)

```powershell
n8n start
```
Open http://localhost:5678 and create the local owner account (it stays on your PC). Keep this terminal open while n8n runs; press Ctrl+C to stop it.

### 2. Gmail credential (you do this; Google Cloud + n8n)

Follow the course guide `3_Creating_OAuthClientID_for_Gmail_API.pdf`. In short:
1. In https://console.cloud.google.com create a project and **enable the Gmail API**.
2. Configure the **OAuth consent screen** (External, Testing) and add your own Gmail address as a **test user**.
3. Create an **OAuth client ID** of type *Web application*. As the **Authorized redirect URI**, paste the "OAuth Redirect URL" shown in n8n's Gmail credential screen (for local n8n: `http://localhost:5678/rest/oauth2-credential/callback`).
4. In n8n: **Credentials → Create → Gmail OAuth2 API**. Paste the Client ID and Client Secret, then click **Sign in with Google**.

The Client Secret goes **only** into n8n. Never paste it into chat, code or Git.

### 3. Postgres credential (you do this; n8n)

**Credentials → Create → Postgres** with the same values as your `.env`: Host (`aws-1-ap-northeast-1.pooler.supabase.com`), Database `postgres`, User (`postgres.<project-ref>`), Password, Port `5432`, **SSL: require**. Click **Test**.

### 4. Gmail label

In Gmail, create a label named **`processed`**.

### 5. Build the workflow (4 nodes)

| # | Node | Settings |
|---|---|---|
| 1 | **Gmail Trigger** | Poll: every minute (testing). Event: Message Received. **Simplify: off.** Filters → Search: `subject:"Daily Orders" has:attachment -label:processed`. Options → **Download Attachments: on**. |
| 2 | **Code** "Parse CSV attachments" | Mode: Run Once for All Items. Paste `n8n/code/parse_csv_attachments.js`. |
| 3 | **Postgres** "Stage file" | Operation: Execute Query. Query: `SELECT * FROM stage_file($1, $2::jsonb, $3);` Options → Query Parameters: `{{ [$json.source_file, $json.rows_json, $json.gmail_message_id] }}` |
| 4 | **Gmail** "Label processed" | Resource: Message. Operation: Add Label. Message ID: `{{ $('Gmail Trigger').item.json.id }}`. Label: `processed`. |

Query parameters (`$1`, `$2`, `$3`) are passed to PostgreSQL separately from the SQL text, so file contents can never be executed as SQL (no SQL injection).

### 6. Test emails (you send these)

Send yourself two emails:

| Subject | Attachments (from `data/raw/`) |
|---|---|
| `Daily Orders India 2025-05-17` | `india/fact_order_line_india_2025-05-17.csv`, `india/fact_aggregate_india_2025-05-17.csv` |
| `Daily Orders USA 2025-05-17` | `usa/fact_order_line_usa_2025-05-17.csv`, `usa/fact_aggregate_usa_2025-05-17.csv` |

### 7. Check the result

Expected staging counts (from profiling):

| Table | India | USA |
|---|---|---|
| `stg_order_lines` | 226 | 109 |
| `stg_orders_aggregate` | 128 | 57 |

In Supabase → SQL Editor:
```sql
SELECT source_file, status, rows_loaded, market FROM etl_file_loads ORDER BY source_file;
```
Then re-run the workflow, or re-send an email: every file should come back as `duplicate` and the counts should stay the same.

### 8. Export the workflow

In n8n: **⋯ → Download**. Save it as `n8n/workflows/daily_orders_ingest.json`. Before committing, check that it contains only credential names/ids, never secrets.

## Status
- [x] Node.js upgraded 20.11.1 → 24.22.3 (winget, official package)
- [x] Migrations 001–002 applied to Supabase; `verify_schema` 42/42 (incl. `stage_file` with a real file, rolled back)
- [x] Code node parser written and checked (4/4 daily files identical to Python `csv`)
- [x] n8n 2.50.14 installed and started (npm 11 skipped some install scripts; n8n still runs. The npm package is a 2.x security-fix line, and n8n recommends Docker for v3.)
- [x] Gmail + Postgres credentials in n8n. Postgres needed **Ignore SSL Issues** on ("SSL certificate is not trusted" otherwise); hardening via Supabase's CA certificate is recorded in PROJECT_STATUS.
- [x] Workflow built (imported from `n8n/workflows/daily_orders_ingest.json`)
- [x] India email: 226 / 128 rows staged, identical to the source CSVs (n8n execution 3, 4.1 s)
- [x] USA email: 109 / 57 rows staged, identical to the source CSVs
- Optional, skipped by choice: duplicate check via n8n (covered by `verify_schema`), publishing for automatic polling
- [x] Workflow definition saved in `n8n/workflows/daily_orders_ingest.json`

✅ **Phase 4 complete (2026-12-16).**
