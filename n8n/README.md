# n8n Workflows

Daily order emails (Gmail) → n8n → Supabase staging tables. Full guide: [phase_04_n8n_automation.md](../docs/project_phases/phase_04_n8n_automation.md).

## Workflow: daily orders ingest
Gmail Trigger → **Code** (`code/parse_csv_attachments.js`: CSV → JSON rows) → **Postgres** (`SELECT * FROM stage_file(...)`) → **Gmail** (add label `processed`).

All load logic (file-type detection, duplicate check, header renaming, insert) is in the SQL function `stage_file()` (`database/migrations/002_stage_file_function.sql`), so the workflow stays small and the logic is tested from Python.

## Layout
- `code/`: JavaScript for Code nodes, kept here so it's reviewed and versioned.
- `workflows/`: exported workflow JSON (n8n → ⋯ → Download).

## Security
- Credentials (Gmail OAuth, Postgres) are configured **in the n8n UI** and stored in n8n's encrypted credential store. They are never kept in this repo.
- Before committing an exported workflow, check that it contains only credential **references** (name/id), not secret values.
