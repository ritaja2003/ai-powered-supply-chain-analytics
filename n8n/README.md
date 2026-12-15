# n8n Workflows

Exported n8n workflow definitions (`.json`) will be stored in `workflows/` (Phase 4).

## Planned workflow
Gmail Trigger → filter emails with sales attachments → extract aggregate + order-line CSVs → parse to JSON → standardize dates → validate → de-duplicate → insert into PostgreSQL (India and USA).

## Security
- Credentials (Gmail OAuth, Supabase/Postgres) are configured **in the n8n UI** and stored in n8n's credential store. They are never kept in this repo.
- Before committing an exported workflow, check that it contains only credential **references** (name/id), not secret values.
