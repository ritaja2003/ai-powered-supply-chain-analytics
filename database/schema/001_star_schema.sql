-- =====================================================================
-- 001_star_schema.sql
-- Star schema for the AI-Powered Supply Chain Analytics Platform.
--
-- Designed in Phase 2 from the profiled CSVs (see
-- docs/data_dictionary/star_schema.md). Run in Phase 3 against Supabase
-- (PostgreSQL). Status: DESIGN DRAFT, not yet executed.
--
-- Load order: dim_date -> dim_customers -> dim_products -> dim_target_orders
--             -> fact_orders_aggregate -> fact_order_lines
-- =====================================================================

-- ---------------------------------------------------------------------
-- Dimensions
-- ---------------------------------------------------------------------

CREATE TABLE dim_date (
    date_key        DATE        PRIMARY KEY,
    year            SMALLINT    NOT NULL,
    quarter         SMALLINT    NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month           SMALLINT    NOT NULL CHECK (month BETWEEN 1 AND 12),
    month_name      TEXT        NOT NULL,             -- 'March'
    year_month      CHAR(7)     NOT NULL,             -- '2025-03'
    iso_week        SMALLINT    NOT NULL CHECK (iso_week BETWEEN 1 AND 53),
    day_of_month    SMALLINT    NOT NULL CHECK (day_of_month BETWEEN 1 AND 31),
    day_of_week     SMALLINT    NOT NULL CHECK (day_of_week BETWEEN 1 AND 7),  -- ISO: 1 = Monday
    day_name        TEXT        NOT NULL,             -- 'Monday'
    is_weekend      BOOLEAN     NOT NULL
);

CREATE TABLE dim_customers (
    customer_id     INTEGER     PRIMARY KEY,
    customer_name   TEXT        NOT NULL,
    city            TEXT        NOT NULL,
    currency        CHAR(3)     NOT NULL CHECK (currency IN ('INR', 'USD')),
    market          TEXT        GENERATED ALWAYS AS (
                        CASE currency WHEN 'INR' THEN 'India'
                                      WHEN 'USD' THEN 'USA' END
                    ) STORED
);

CREATE TABLE dim_products (
    product_id      INTEGER         PRIMARY KEY,
    product_name    TEXT            NOT NULL UNIQUE,
    category        TEXT            NOT NULL CHECK (category IN ('Dairy', 'Food', 'Beverages')),
    price_inr       NUMERIC(10, 2)  NOT NULL CHECK (price_inr > 0),
    price_usd       NUMERIC(10, 2)  NOT NULL CHECK (price_usd > 0)
);

CREATE TABLE dim_target_orders (
    customer_id         INTEGER         PRIMARY KEY REFERENCES dim_customers (customer_id),
    ontime_target_pct   NUMERIC(5, 2)   NOT NULL CHECK (ontime_target_pct BETWEEN 0 AND 100),
    infull_target_pct   NUMERIC(5, 2)   NOT NULL CHECK (infull_target_pct BETWEEN 0 AND 100),
    otif_target_pct     NUMERIC(5, 2)   NOT NULL CHECK (otif_target_pct BETWEEN 0 AND 100)
);

-- ---------------------------------------------------------------------
-- Facts
-- ---------------------------------------------------------------------

-- One row per order. Recalculated flags (on_time, in_full, otif) are the
-- roll-up of fact_order_lines, written by the Python loader (finding F4).
-- They are NULL until the order's lines have been loaded.
CREATE TABLE fact_orders_aggregate (
    order_id                VARCHAR(20) PRIMARY KEY,
    customer_id             INTEGER     NOT NULL REFERENCES dim_customers (customer_id),
    order_placement_date    DATE        NOT NULL REFERENCES dim_date (date_key),
    on_time                 BOOLEAN,
    in_full                 BOOLEAN,
    otif                    BOOLEAN,
    src_on_time             BOOLEAN     NOT NULL,
    src_in_full             BOOLEAN     NOT NULL,
    src_otif                BOOLEAN     NOT NULL,
    source_file             TEXT        NOT NULL,
    loaded_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (otif IS NULL OR otif = (on_time AND in_full))
);

-- One row per order line (order x product). Delivery flags are GENERATED
-- by the database from dates and quantities, so a wrong supplied flag can
-- never reach a KPI (finding F4). Supplied flags are kept as src_*.
-- (PostgreSQL does not allow one generated column to reference another,
-- so otif repeats both conditions.)
CREATE TABLE fact_order_lines (
    order_id                VARCHAR(20) NOT NULL REFERENCES fact_orders_aggregate (order_id),
    product_id              INTEGER     NOT NULL REFERENCES dim_products (product_id),
    customer_id             INTEGER     NOT NULL REFERENCES dim_customers (customer_id),
    order_placement_date    DATE        NOT NULL REFERENCES dim_date (date_key),
    agreed_delivery_date    DATE        NOT NULL,
    actual_delivery_date    DATE        NOT NULL,
    order_qty               INTEGER     NOT NULL CHECK (order_qty > 0),
    delivery_qty            INTEGER     NOT NULL CHECK (delivery_qty >= 0),
    on_time                 BOOLEAN     GENERATED ALWAYS AS (actual_delivery_date <= agreed_delivery_date) STORED,
    in_full                 BOOLEAN     GENERATED ALWAYS AS (delivery_qty >= order_qty) STORED,
    otif                    BOOLEAN     GENERATED ALWAYS AS (
                                actual_delivery_date <= agreed_delivery_date
                                AND delivery_qty >= order_qty
                            ) STORED,
    src_on_time             BOOLEAN     NOT NULL,
    src_in_full             BOOLEAN     NOT NULL,
    src_otif                BOOLEAN     NOT NULL,
    source_file             TEXT        NOT NULL,
    loaded_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (order_id, product_id),
    CHECK (agreed_delivery_date >= order_placement_date)
);

-- ---------------------------------------------------------------------
-- Supporting tables
-- ---------------------------------------------------------------------

-- Daily FX rates from Open Exchange Rates (Phase 6).
CREATE TABLE fx_rates (
    rate_date       DATE            NOT NULL REFERENCES dim_date (date_key),
    base_currency   CHAR(3)         NOT NULL,
    quote_currency  CHAR(3)         NOT NULL,
    rate            NUMERIC(18, 8)  NOT NULL CHECK (rate > 0),  -- 1 base = rate quote
    source          TEXT            NOT NULL DEFAULT 'openexchangerates',
    fetched_at      TIMESTAMPTZ     NOT NULL DEFAULT now(),
    PRIMARY KEY (rate_date, base_currency, quote_currency)
);

-- One row per processed source file, so re-running n8n never loads the
-- same attachment twice (Phases 4-5).
CREATE TABLE etl_file_loads (
    source_file     TEXT        PRIMARY KEY,
    batch_type      TEXT        NOT NULL CHECK (batch_type IN ('historical', 'daily')),
    market          TEXT        CHECK (market IN ('India', 'USA')),   -- NULL for historical (both)
    rows_loaded     INTEGER     NOT NULL CHECK (rows_loaded >= 0),
    flag_mismatches INTEGER     NOT NULL DEFAULT 0,                    -- supplied vs recalculated (F4)
    status          TEXT        NOT NULL CHECK (status IN ('loaded', 'failed')),
    loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- Indexes on foreign keys used for joins and filters
-- (primary keys are indexed automatically)
-- ---------------------------------------------------------------------

CREATE INDEX idx_orders_customer   ON fact_orders_aggregate (customer_id);
CREATE INDEX idx_orders_date       ON fact_orders_aggregate (order_placement_date);
CREATE INDEX idx_lines_product     ON fact_order_lines (product_id);
CREATE INDEX idx_lines_customer    ON fact_order_lines (customer_id);
CREATE INDEX idx_lines_date        ON fact_order_lines (order_placement_date);
