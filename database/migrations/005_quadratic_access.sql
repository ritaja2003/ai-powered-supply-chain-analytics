-- =====================================================================
-- Migration 005: data for Quadratic AI, and a read-only role (Phase 8)
--
-- v_fact_summary: the course's "fact_summary" as a view, one row per
-- order line, with order value in INR:
--     India (INR customers): price_inr * order_qty
--     USA   (USD customers): price_usd * USD->INR rate of the order date * order_qty
-- plus the shortfall value (undelivered qty * unit price) and delay days.
--
-- kpi_reader: a NOLOGIN group role that may only SELECT the analytics
-- tables and views. No staging tables, no load log, no write rights.
-- The actual login for Quadratic is created by the user in the Supabase
-- SQL editor (so the password never enters this repository):
--     CREATE ROLE quadratic_reader LOGIN PASSWORD '<choose one>' IN ROLE kpi_reader;
-- =====================================================================

CREATE VIEW v_fact_summary WITH (security_invoker = true) AS
SELECT l.order_id, l.product_id, p.product_name, p.category,
       l.customer_id, c.customer_name, c.city, c.market, c.currency,
       l.order_placement_date, l.agreed_delivery_date, l.actual_delivery_date,
       l.order_qty, l.delivery_qty,
       GREATEST(l.order_qty - l.delivery_qty, 0)                          AS undelivered_qty,
       GREATEST(l.actual_delivery_date - l.agreed_delivery_date, 0)      AS delay_days,
       l.on_time, l.in_full, l.otif,
       f.rate                                                            AS usd_inr_rate,
       CASE c.currency WHEN 'INR' THEN p.price_inr
                       ELSE round(p.price_usd * f.rate, 4) END           AS unit_price_inr,
       CASE c.currency WHEN 'INR' THEN p.price_inr * l.order_qty
                       ELSE round(p.price_usd * f.rate * l.order_qty, 2) END AS total_amount_inr,
       CASE c.currency WHEN 'INR' THEN p.price_inr * GREATEST(l.order_qty - l.delivery_qty, 0)
                       ELSE round(p.price_usd * f.rate * GREATEST(l.order_qty - l.delivery_qty, 0), 2)
       END                                                               AS undelivered_amount_inr
FROM fact_order_lines l
JOIN dim_customers c USING (customer_id)
JOIN dim_products  p USING (product_id)
LEFT JOIN fx_rates f
       ON f.rate_date = l.order_placement_date
      AND f.base_currency = 'USD' AND f.quote_currency = 'INR';

REVOKE ALL ON v_fact_summary FROM PUBLIC;

-- ── read-only group role ───────────────────────────────────────────────
DO $$
DECLARE r TEXT;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kpi_reader') THEN
        CREATE ROLE kpi_reader NOLOGIN;
    END IF;
    FOREACH r IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            EXECUTE format('REVOKE ALL ON v_fact_summary FROM %I', r);
        END IF;
    END LOOP;
END $$;

GRANT USAGE ON SCHEMA public TO kpi_reader;
GRANT SELECT ON
    dim_date, dim_customers, dim_products, dim_target_orders,
    fact_orders_aggregate, fact_order_lines, fx_rates,
    v_line_facts, v_order_facts, v_fact_summary,
    v_kpi_overall, v_kpi_by_market, v_kpi_by_customer, v_kpi_by_product, v_kpi_by_week
TO kpi_reader;

-- RLS is on with no policies, which blocks every role except the owner.
-- These policies let kpi_reader (and its members) read, and nothing else.
CREATE POLICY kpi_reader_select ON dim_date              FOR SELECT TO kpi_reader USING (true);
CREATE POLICY kpi_reader_select ON dim_customers         FOR SELECT TO kpi_reader USING (true);
CREATE POLICY kpi_reader_select ON dim_products          FOR SELECT TO kpi_reader USING (true);
CREATE POLICY kpi_reader_select ON dim_target_orders     FOR SELECT TO kpi_reader USING (true);
CREATE POLICY kpi_reader_select ON fact_orders_aggregate FOR SELECT TO kpi_reader USING (true);
CREATE POLICY kpi_reader_select ON fact_order_lines      FOR SELECT TO kpi_reader USING (true);
CREATE POLICY kpi_reader_select ON fx_rates              FOR SELECT TO kpi_reader USING (true);
