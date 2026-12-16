-- =====================================================================
-- Migration 001: staging tables for files arriving by email (Phase 4)
--
-- n8n inserts each daily CSV here EXACTLY as received: every value is
-- TEXT, so a malformed file can never fail the insert or be silently
-- coerced. Python (Phase 5) validates staged rows and moves them into the
-- star schema. Columns follow the CSV headers, in snake_case:
--   "In Full" -> in_full, "On Time" -> on_time, "On Time In Full" -> on_time_in_full
-- =====================================================================

CREATE TABLE stg_order_lines (
    stg_id                  BIGSERIAL   PRIMARY KEY,
    order_id                TEXT,
    order_placement_date    TEXT,
    customer_id             TEXT,
    product_id              TEXT,
    order_qty               TEXT,
    agreed_delivery_date    TEXT,
    actual_delivery_date    TEXT,
    delivery_qty            TEXT,
    in_full                 TEXT,
    on_time                 TEXT,
    on_time_in_full         TEXT,
    source_file             TEXT        NOT NULL,   -- attachment file name
    gmail_message_id        TEXT,                   -- email it came from (traceability)
    staged_at               TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE stg_orders_aggregate (
    stg_id                  BIGSERIAL   PRIMARY KEY,
    order_id                TEXT,
    customer_id             TEXT,
    order_placement_date    TEXT,
    on_time                 TEXT,
    in_full                 TEXT,
    otif                    TEXT,
    source_file             TEXT        NOT NULL,
    gmail_message_id        TEXT,
    staged_at               TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_stg_lines_source ON stg_order_lines (source_file);
CREATE INDEX idx_stg_agg_source   ON stg_orders_aggregate (source_file);

ALTER TABLE stg_order_lines      ENABLE ROW LEVEL SECURITY;
ALTER TABLE stg_orders_aggregate ENABLE ROW LEVEL SECURITY;

-- etl_file_loads tracks each file through the pipeline:
--   staged   = n8n inserted it into staging
--   loaded   = Python moved it into the star schema
--   rejected = Python found it invalid (kept in staging for inspection)
--   failed   = an unexpected error
ALTER TABLE etl_file_loads DROP CONSTRAINT etl_file_loads_status_check;
ALTER TABLE etl_file_loads ADD CONSTRAINT etl_file_loads_status_check
    CHECK (status IN ('staged', 'loaded', 'rejected', 'failed'));
ALTER TABLE etl_file_loads ADD COLUMN gmail_message_id TEXT;
