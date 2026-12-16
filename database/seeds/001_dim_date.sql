-- =====================================================================
-- 001_dim_date.sql
-- Fill dim_date with one row per day for 2025-01-01 → 2026-12-31.
--
-- The data needs 2025-03-01 (first order) → 2025-06-04 (last delivery).
-- Two full years leave room for future daily files and FX rates.
-- Safe to re-run: existing dates are skipped (ON CONFLICT DO NOTHING).
-- Expected result: 730 rows.
-- =====================================================================

INSERT INTO dim_date (
    date_key, year, quarter, month, month_name, year_month,
    iso_week, day_of_month, day_of_week, day_name, is_weekend
)
SELECT
    d::date                                   AS date_key,
    EXTRACT(YEAR    FROM d)::smallint         AS year,
    EXTRACT(QUARTER FROM d)::smallint         AS quarter,
    EXTRACT(MONTH   FROM d)::smallint         AS month,
    TRIM(TO_CHAR(d, 'Month'))                 AS month_name,    -- 'March'
    TO_CHAR(d, 'YYYY-MM')                     AS year_month,    -- '2025-03'
    EXTRACT(WEEK    FROM d)::smallint         AS iso_week,      -- ISO 8601 week
    EXTRACT(DAY     FROM d)::smallint         AS day_of_month,
    EXTRACT(ISODOW  FROM d)::smallint         AS day_of_week,   -- 1 = Monday
    TRIM(TO_CHAR(d, 'Day'))                   AS day_name,      -- 'Monday'
    EXTRACT(ISODOW  FROM d) IN (6, 7)         AS is_weekend
FROM generate_series(DATE '2025-01-01', DATE '2026-12-31', INTERVAL '1 day') AS d
ON CONFLICT (date_key) DO NOTHING;
