-- =====================================================================
-- 002_enable_rls.sql
-- Lock down Supabase's auto-generated REST API.
--
-- Supabase publishes every table in the `public` schema through its Data
-- API, which anyone holding the project's public "anon" key can call.
-- Enabling Row Level Security with NO policies means that API returns no
-- rows and accepts no writes. Our pipeline connects as the `postgres`
-- database user, which bypasses RLS, so Python, n8n and SQL keep working.
--
-- Every table created in 001_star_schema.sql must be listed here
-- (tests/test_db_setup.py checks this).
-- =====================================================================

ALTER TABLE dim_date              ENABLE ROW LEVEL SECURITY;
ALTER TABLE dim_customers         ENABLE ROW LEVEL SECURITY;
ALTER TABLE dim_products          ENABLE ROW LEVEL SECURITY;
ALTER TABLE dim_target_orders     ENABLE ROW LEVEL SECURITY;
ALTER TABLE fact_orders_aggregate ENABLE ROW LEVEL SECURITY;
ALTER TABLE fact_order_lines      ENABLE ROW LEVEL SECURITY;
ALTER TABLE fx_rates              ENABLE ROW LEVEL SECURITY;
ALTER TABLE etl_file_loads        ENABLE ROW LEVEL SECURITY;
