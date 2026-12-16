-- =====================================================================
-- Migration 004: supply chain KPI views (Phase 7)
--
-- Grain rules (never mix them):
--   Line level  (fact_order_lines):
--     line_fill_rate_pct   = lines delivered in full / total lines * 100
--     volume_fill_rate_pct = sum(delivery_qty) / sum(order_qty) * 100
--   Order level (fact_orders_aggregate, flags rolled up from lines):
--     on_time_pct = orders on time  / total orders * 100
--     in_full_pct = orders in full  / total orders * 100
--     otif_pct    = orders OTIF     / total orders * 100
-- Product views carry line-level KPIs only: an order spans several
-- products, so "orders on time per product" has no clean meaning.
--
-- Percentages are rounded to 2 decimals. Python recomputes every value
-- independently from the raw CSVs (src/analytics/validate_kpis.py).
--
-- security_invoker: the views run with the caller's rights, so Row Level
-- Security on the base tables still applies (no data leak via the API).
-- =====================================================================

CREATE VIEW v_line_facts WITH (security_invoker = true) AS
SELECT l.order_id, l.product_id, p.product_name, p.category,
       l.customer_id, c.market, l.order_placement_date,
       date_trunc('week', l.order_placement_date)::date AS week_start,   -- Monday
       l.order_qty, l.delivery_qty, l.on_time, l.in_full, l.otif
FROM fact_order_lines l
JOIN dim_customers c USING (customer_id)
JOIN dim_products  p USING (product_id);

CREATE VIEW v_order_facts WITH (security_invoker = true) AS
SELECT a.order_id, a.customer_id, c.market, a.order_placement_date,
       date_trunc('week', a.order_placement_date)::date AS week_start,
       a.on_time, a.in_full, a.otif
FROM fact_orders_aggregate a
JOIN dim_customers c USING (customer_id);

-- ── overall ────────────────────────────────────────────────────────────
CREATE VIEW v_kpi_overall WITH (security_invoker = true) AS
WITH o AS (
    SELECT count(*) AS total_orders,
           count(*) FILTER (WHERE on_time) AS orders_on_time,
           count(*) FILTER (WHERE in_full) AS orders_in_full,
           count(*) FILTER (WHERE otif)    AS orders_otif
    FROM v_order_facts),
l AS (
    SELECT count(*) AS total_lines,
           count(*) FILTER (WHERE in_full) AS lines_in_full,
           sum(order_qty) AS qty_ordered, sum(delivery_qty) AS qty_delivered
    FROM v_line_facts)
SELECT o.total_orders, o.orders_on_time, o.orders_in_full, o.orders_otif,
       round(100.0 * o.orders_on_time / NULLIF(o.total_orders, 0), 2) AS on_time_pct,
       round(100.0 * o.orders_in_full / NULLIF(o.total_orders, 0), 2) AS in_full_pct,
       round(100.0 * o.orders_otif    / NULLIF(o.total_orders, 0), 2) AS otif_pct,
       l.total_lines, l.lines_in_full, l.qty_ordered, l.qty_delivered,
       round(100.0 * l.lines_in_full / NULLIF(l.total_lines, 0), 2) AS line_fill_rate_pct,
       round(100.0 * l.qty_delivered / NULLIF(l.qty_ordered, 0), 2) AS volume_fill_rate_pct
FROM o CROSS JOIN l;

-- ── by market ──────────────────────────────────────────────────────────
CREATE VIEW v_kpi_by_market WITH (security_invoker = true) AS
WITH o AS (
    SELECT market, count(*) AS total_orders,
           count(*) FILTER (WHERE on_time) AS orders_on_time,
           count(*) FILTER (WHERE in_full) AS orders_in_full,
           count(*) FILTER (WHERE otif)    AS orders_otif
    FROM v_order_facts GROUP BY market),
l AS (
    SELECT market, count(*) AS total_lines,
           count(*) FILTER (WHERE in_full) AS lines_in_full,
           sum(order_qty) AS qty_ordered, sum(delivery_qty) AS qty_delivered
    FROM v_line_facts GROUP BY market)
SELECT market, o.total_orders, o.orders_on_time, o.orders_in_full, o.orders_otif,
       round(100.0 * o.orders_on_time / o.total_orders, 2) AS on_time_pct,
       round(100.0 * o.orders_in_full / o.total_orders, 2) AS in_full_pct,
       round(100.0 * o.orders_otif    / o.total_orders, 2) AS otif_pct,
       l.total_lines, l.lines_in_full, l.qty_ordered, l.qty_delivered,
       round(100.0 * l.lines_in_full / l.total_lines, 2) AS line_fill_rate_pct,
       round(100.0 * l.qty_delivered / NULLIF(l.qty_ordered, 0), 2) AS volume_fill_rate_pct
FROM o JOIN l USING (market);

-- ── by customer, against its targets ───────────────────────────────────
CREATE VIEW v_kpi_by_customer WITH (security_invoker = true) AS
WITH o AS (
    SELECT customer_id, count(*) AS total_orders,
           count(*) FILTER (WHERE on_time) AS orders_on_time,
           count(*) FILTER (WHERE in_full) AS orders_in_full,
           count(*) FILTER (WHERE otif)    AS orders_otif
    FROM v_order_facts GROUP BY customer_id),
l AS (
    SELECT customer_id, count(*) AS total_lines,
           count(*) FILTER (WHERE in_full) AS lines_in_full,
           sum(order_qty) AS qty_ordered, sum(delivery_qty) AS qty_delivered
    FROM v_line_facts GROUP BY customer_id),
k AS (
    SELECT customer_id, o.total_orders, o.orders_on_time, o.orders_in_full, o.orders_otif,
           round(100.0 * o.orders_on_time / o.total_orders, 2) AS on_time_pct,
           round(100.0 * o.orders_in_full / o.total_orders, 2) AS in_full_pct,
           round(100.0 * o.orders_otif    / o.total_orders, 2) AS otif_pct,
           l.total_lines, l.lines_in_full, l.qty_ordered, l.qty_delivered,
           round(100.0 * l.lines_in_full / l.total_lines, 2) AS line_fill_rate_pct,
           round(100.0 * l.qty_delivered / NULLIF(l.qty_ordered, 0), 2) AS volume_fill_rate_pct
    FROM o JOIN l USING (customer_id))
SELECT k.customer_id, c.customer_name, c.city, c.market,
       k.total_orders, k.orders_on_time, k.orders_in_full, k.orders_otif,
       k.on_time_pct, k.in_full_pct, k.otif_pct,
       k.total_lines, k.lines_in_full, k.qty_ordered, k.qty_delivered,
       k.line_fill_rate_pct, k.volume_fill_rate_pct,
       t.ontime_target_pct, t.infull_target_pct, t.otif_target_pct,
       k.on_time_pct - t.ontime_target_pct AS on_time_gap_pts,   -- negative = below target
       k.in_full_pct - t.infull_target_pct AS in_full_gap_pts,
       k.otif_pct    - t.otif_target_pct   AS otif_gap_pts
FROM k
JOIN dim_customers c USING (customer_id)
LEFT JOIN dim_target_orders t USING (customer_id);

-- ── by product (line-level KPIs only) ──────────────────────────────────
CREATE VIEW v_kpi_by_product WITH (security_invoker = true) AS
SELECT product_id, product_name, category,
       count(*) AS total_lines,
       count(*) FILTER (WHERE in_full) AS lines_in_full,
       sum(order_qty) AS qty_ordered, sum(delivery_qty) AS qty_delivered,
       round(100.0 * count(*) FILTER (WHERE in_full) / count(*), 2) AS line_fill_rate_pct,
       round(100.0 * sum(delivery_qty) / NULLIF(sum(order_qty), 0), 2) AS volume_fill_rate_pct
FROM v_line_facts
GROUP BY product_id, product_name, category;

-- ── by week (Monday start) and market ──────────────────────────────────
CREATE VIEW v_kpi_by_week WITH (security_invoker = true) AS
WITH o AS (
    SELECT week_start, market, count(*) AS total_orders,
           count(*) FILTER (WHERE on_time) AS orders_on_time,
           count(*) FILTER (WHERE in_full) AS orders_in_full,
           count(*) FILTER (WHERE otif)    AS orders_otif,
           count(DISTINCT order_placement_date) AS order_days
    FROM v_order_facts GROUP BY week_start, market),
l AS (
    SELECT week_start, market, count(*) AS total_lines,
           count(*) FILTER (WHERE in_full) AS lines_in_full,
           sum(order_qty) AS qty_ordered, sum(delivery_qty) AS qty_delivered
    FROM v_line_facts GROUP BY week_start, market)
SELECT week_start, market, o.order_days,
       o.total_orders, o.orders_on_time, o.orders_in_full, o.orders_otif,
       round(100.0 * o.orders_on_time / o.total_orders, 2) AS on_time_pct,
       round(100.0 * o.orders_in_full / o.total_orders, 2) AS in_full_pct,
       round(100.0 * o.orders_otif    / o.total_orders, 2) AS otif_pct,
       l.total_lines, l.lines_in_full, l.qty_ordered, l.qty_delivered,
       round(100.0 * l.lines_in_full / l.total_lines, 2) AS line_fill_rate_pct,
       round(100.0 * l.qty_delivered / NULLIF(l.qty_ordered, 0), 2) AS volume_fill_rate_pct
FROM o JOIN l USING (week_start, market);

-- Views are for the postgres role (Python, n8n, Quadratic via a direct
-- connection), not for Supabase's public API roles.
REVOKE ALL ON v_line_facts, v_order_facts, v_kpi_overall, v_kpi_by_market,
              v_kpi_by_customer, v_kpi_by_product, v_kpi_by_week FROM PUBLIC;
DO $$
DECLARE r TEXT;
BEGIN
    FOREACH r IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            EXECUTE format('REVOKE ALL ON v_line_facts, v_order_facts, v_kpi_overall, v_kpi_by_market, '
                           'v_kpi_by_customer, v_kpi_by_product, v_kpi_by_week FROM %I', r);
        END IF;
    END LOOP;
END $$;
