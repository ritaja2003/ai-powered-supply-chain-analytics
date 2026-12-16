# Phase 8: Quadratic AI Analysis

**Goal:** let Quadratic's AI analyse the data directly from Supabase, safely, and check every answer.

## What was built
| File | Purpose |
|---|---|
| `database/migrations/005_quadratic_access.sql` | `v_fact_summary` (course "fact_summary": one row per order line, order value in INR, undelivered value, delay days) and `kpi_reader`, a SELECT-only group role with RLS read policies on the analytics tables. No access to staging tables or the load log. |
| `src/analytics/quadratic_answer_key.py` | Answers the 7 course prompts in SQL and in Python (raw CSVs) and requires agreement. |
| `reports/quadratic/answer_key.md` | Prompts + expected answers. |
| `reports/quadratic/validation.md` | Quadratic's answers compared with the key. |
| `docs/screenshots/quadratic/` | Screenshots of Quadratic's results (account name cropped out). |

## Access set-up
1. Migration 005 creates `kpi_reader`; verified (rolled back) that it reads the views but is denied staging tables, the load log, INSERT, UPDATE and DELETE.
2. The user created the login in the Supabase SQL editor, with a password only they know:
   `CREATE ROLE quadratic_reader LOGIN PASSWORD '...' IN ROLE kpi_reader;` plus `default_transaction_read_only = on` and `statement_timeout = 60s`.
3. Quadratic: Connections → PostgreSQL, Session pooler host, user `quadratic_reader.<project-ref>`.
   First attempt failed with "password authentication failed"; fixed by resetting the password with `ALTER ROLE` and re-entering it in Quadratic.

## Result
- Quadratic matched exactly on the 7 KPIs, the top 5 India customers and In-Full by category.
- It ranked the top 5 customers wrongly and understated revenue loss, because it valued USA orders with the INR price list. Recomputing with INR prices reproduces its numbers exactly (₹614,134,115 total, ₹21,139,555 loss).
- Lesson: AI answers on rates were reliable; money figures needed the independent answer key.

✅ **Phase 8 complete (2026-12-16).**
