-- =====================================================================
-- Migration 002: stage_file() - the single entry point n8n calls
--
-- n8n parses one CSV attachment into a JSON array of row objects (keys =
-- raw CSV headers) and calls:
--     SELECT * FROM stage_file('<file name>', '<rows as JSON>', '<gmail message id>');
--
-- In ONE transaction the function:
--   1. works out the file type and market from the file name
--   2. registers the file in etl_file_loads as 'staged'; if the file name is
--      already registered it does nothing and returns 'duplicate', so a
--      re-sent or re-processed email can never load data twice
--   3. normalises headers to snake_case ("On Time In Full" -> on_time_in_full)
--   4. inserts the rows, as text, into the matching staging table
--
-- Keeping this logic in SQL (not in n8n nodes) means it is version
-- controlled, testable from Python, and the same for any caller.
-- =====================================================================

CREATE OR REPLACE FUNCTION stage_file(
    p_source_file       TEXT,
    p_rows              JSONB,
    p_gmail_message_id  TEXT DEFAULT NULL
)
RETURNS TABLE (source_file TEXT, kind TEXT, market TEXT, status TEXT, rows_staged INTEGER)
LANGUAGE plpgsql
SET search_path = public
AS $$
#variable_conflict use_column
DECLARE
    v_kind     TEXT;
    v_market   TEXT;
    v_rows     JSONB;
    v_count    INTEGER;
    v_inserted INTEGER;
BEGIN
    -- 1. File type and market from the name, e.g. fact_order_line_india_2025-05-17.csv
    v_kind := CASE
        WHEN p_source_file ~* '^fact_order_line_(india|usa)_\d{4}-\d{2}-\d{2}\.csv$' THEN 'order_lines'
        WHEN p_source_file ~* '^fact_aggregate_(india|usa)_\d{4}-\d{2}-\d{2}\.csv$'  THEN 'orders_aggregate'
    END;
    IF v_kind IS NULL THEN
        RAISE EXCEPTION 'stage_file: unrecognised file name "%". Expected fact_order_line_<india|usa>_YYYY-MM-DD.csv or fact_aggregate_<india|usa>_YYYY-MM-DD.csv', p_source_file
            USING ERRCODE = 'invalid_parameter_value';
    END IF;
    v_market := CASE WHEN p_source_file ~* '_india_' THEN 'India' ELSE 'USA' END;

    IF p_rows IS NULL OR jsonb_typeof(p_rows) <> 'array' OR jsonb_array_length(p_rows) = 0 THEN
        RAISE EXCEPTION 'stage_file: "%" has no rows (expected a non-empty JSON array)', p_source_file
            USING ERRCODE = 'invalid_parameter_value';
    END IF;
    v_count := jsonb_array_length(p_rows);

    -- 2. Register the file; a name seen before means a duplicate.
    INSERT INTO etl_file_loads AS f (source_file, batch_type, market, rows_loaded, status, gmail_message_id)
    VALUES (p_source_file, 'daily', v_market, v_count, 'staged', p_gmail_message_id)
    ON CONFLICT ON CONSTRAINT etl_file_loads_pkey DO NOTHING;
    GET DIAGNOSTICS v_inserted = ROW_COUNT;
    IF v_inserted = 0 THEN
        RETURN QUERY SELECT p_source_file, v_kind, v_market, 'duplicate'::TEXT, 0;
        RETURN;
    END IF;

    -- 3. Normalise keys: trim, lower case, spaces -> underscores.
    SELECT jsonb_agg(
               (SELECT jsonb_object_agg(lower(replace(trim(e.key), ' ', '_')), e.value)
                FROM jsonb_each_text(r.elem) AS e)
               ORDER BY r.ord)
    INTO v_rows
    FROM jsonb_array_elements(p_rows) WITH ORDINALITY AS r(elem, ord);

    -- 4. Insert into the matching staging table. Unknown keys are ignored;
    --    missing ones become NULL and are caught by Python validation.
    IF v_kind = 'order_lines' THEN
        INSERT INTO stg_order_lines (
            order_id, order_placement_date, customer_id, product_id, order_qty,
            agreed_delivery_date, actual_delivery_date, delivery_qty,
            in_full, on_time, on_time_in_full, source_file, gmail_message_id)
        SELECT x.order_id, x.order_placement_date, x.customer_id, x.product_id, x.order_qty,
               x.agreed_delivery_date, x.actual_delivery_date, x.delivery_qty,
               x.in_full, x.on_time, x.on_time_in_full, p_source_file, p_gmail_message_id
        FROM jsonb_populate_recordset(NULL::stg_order_lines, v_rows) AS x;
    ELSE
        INSERT INTO stg_orders_aggregate (
            order_id, customer_id, order_placement_date, on_time, in_full, otif,
            source_file, gmail_message_id)
        SELECT x.order_id, x.customer_id, x.order_placement_date, x.on_time, x.in_full, x.otif,
               p_source_file, p_gmail_message_id
        FROM jsonb_populate_recordset(NULL::stg_orders_aggregate, v_rows) AS x;
    END IF;

    RETURN QUERY SELECT p_source_file, v_kind, v_market, 'staged'::TEXT, v_count;
END;
$$;

-- Only the pipeline's database user may call it, not Supabase's API roles.
REVOKE ALL ON FUNCTION stage_file(TEXT, JSONB, TEXT) FROM PUBLIC;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
        REVOKE ALL ON FUNCTION stage_file(TEXT, JSONB, TEXT) FROM anon, authenticated;
    END IF;
END $$;
