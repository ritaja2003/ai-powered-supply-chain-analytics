-- =====================================================================
-- Migration 003: details for the Phase 5 loader in etl_file_loads
--
--   error_message  why a file was rejected (validation problems), or NULL
--   processed_at   when Python moved the file into the star schema / rejected it
--
-- flag_mismatches (already present) counts rows whose supplied delivery
-- flags differ from the recalculated ones (finding F4).
-- =====================================================================

ALTER TABLE etl_file_loads ADD COLUMN error_message TEXT;
ALTER TABLE etl_file_loads ADD COLUMN processed_at  TIMESTAMPTZ;
