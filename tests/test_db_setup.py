"""Tests for the Phase 3 database setup code. No database connection needed."""

from pathlib import Path

import pytest

from src.db_setup.migrate import checksum, plan
from src.db_setup.sql_files import (
    SEEDS_DIR,
    baseline_tables,
    expected_tables,
    migration_files,
    ordered_sql_files,
    rls_tables,
    tables_created,
)
from src.db_setup.verify_schema import EXPECTED_FKS
from src.utils.db import ConfigError, build_url, load_settings

VALID_ENV = {
    "SUPABASE_DB_HOST": "aws-0-ap-south-1.pooler.supabase.com",
    "SUPABASE_DB_PORT": "5432",
    "SUPABASE_DB_NAME": "postgres",
    "SUPABASE_DB_USER": "postgres.abcdefghijkl",
    "SUPABASE_DB_PASSWORD": "p@ss:w/rd#1",  # special characters on purpose
    "SUPABASE_DB_SSLMODE": "require",
}


# ── settings ──────────────────────────────────────────────────────────

def test_load_settings_valid():
    s = load_settings(env=VALID_ENV)
    assert s.host == VALID_ENV["SUPABASE_DB_HOST"]
    assert s.port == 5432
    assert s.sslmode == "require"


def test_missing_variable_is_reported_by_name():
    env = {k: v for k, v in VALID_ENV.items() if k != "SUPABASE_DB_PASSWORD"}
    with pytest.raises(ConfigError, match="SUPABASE_DB_PASSWORD"):
        load_settings(env=env)


def test_placeholder_value_is_rejected():
    env = dict(VALID_ENV, SUPABASE_DB_PASSWORD="change-me")
    with pytest.raises(ConfigError, match="example value"):
        load_settings(env=env)


def test_non_numeric_port_is_rejected():
    with pytest.raises(ConfigError, match="PORT"):
        load_settings(env=dict(VALID_ENV, SUPABASE_DB_PORT="abc"))


def test_password_never_appears_in_repr_or_url_string():
    s = load_settings(env=VALID_ENV)
    url = build_url(s)
    assert VALID_ENV["SUPABASE_DB_PASSWORD"] not in repr(s)
    assert VALID_ENV["SUPABASE_DB_PASSWORD"] not in str(url)  # SQLAlchemy masks it as ***
    assert url.password == VALID_ENV["SUPABASE_DB_PASSWORD"]   # but the real value is kept
    assert url.query["sslmode"] == "require"


# ── SQL files ─────────────────────────────────────────────────────────

def test_schema_files_run_before_seeds_in_name_order():
    files = ordered_sql_files()
    names = [f.name for f in files]
    assert names[:2] == ["001_star_schema.sql", "002_enable_rls.sql"]
    assert names[-1] == "001_dim_date.sql"
    assert files[-1].parent == SEEDS_DIR


def test_tables_created_parses_ddl():
    sql = "CREATE TABLE a (x int);\n  create table b_c (y int);\n-- CREATE TABLE not_this\n"
    assert tables_created(sql) == ["a", "b_c"]


BASELINE = [
    "dim_date", "dim_customers", "dim_products", "dim_target_orders",
    "fact_orders_aggregate", "fact_order_lines", "fx_rates", "etl_file_loads",
]


def test_baseline_tables_match_the_design():
    assert sorted(baseline_tables()) == sorted(BASELINE)


def test_migrations_add_the_staging_tables():
    assert sorted(expected_tables()) == sorted(BASELINE + ["stg_order_lines", "stg_orders_aggregate"])


def test_every_table_has_rls_enabled():
    assert sorted(rls_tables()) == sorted(expected_tables())


def test_staging_columns_cover_every_csv_header():
    # Every header of the daily CSVs must have a staging column (snake_case).
    sql = migration_files()[0].read_text(encoding="utf-8")
    line_headers = ["order_id", "order_placement_date", "customer_id", "product_id", "order_qty",
                    "agreed_delivery_date", "actual_delivery_date", "delivery_qty",
                    "in_full", "on_time", "on_time_in_full"]
    agg_headers = ["order_id", "customer_id", "order_placement_date", "on_time", "in_full", "otif"]
    lines_ddl = sql.split("CREATE TABLE stg_order_lines")[1].split(");")[0]
    agg_ddl = sql.split("CREATE TABLE stg_orders_aggregate")[1].split(");")[0]
    for h in line_headers:
        assert f"    {h} " in lines_ddl, h
    for h in agg_headers:
        assert f"    {h} " in agg_ddl, h


# ── migrations ────────────────────────────────────────────────────────

def test_checksum_ignores_line_ending_style(tmp_path):
    lf, crlf = tmp_path / "lf.sql", tmp_path / "crlf.sql"
    lf.write_bytes(b"SELECT 1;\nSELECT 2;\n")
    crlf.write_bytes(b"SELECT 1;\r\nSELECT 2;\r\n")
    assert checksum(lf) == checksum(crlf)


def test_plan_finds_pending_and_edited_migrations(tmp_path):
    a, b, c = (tmp_path / n for n in ("001_a.sql", "002_b.sql", "003_c.sql"))
    for f in (a, b, c):
        f.write_text(f"-- {f.name}", encoding="utf-8")
    applied = {"001_a.sql": checksum(a), "002_b.sql": "0" * 64}  # 002 was edited after applying
    pending, changed = plan([a, b, c], applied)
    assert [f.name for f in pending] == ["003_c.sql"]
    assert changed == ["002_b.sql"]


def test_dimensions_are_created_before_the_tables_that_reference_them():
    order = expected_tables()
    for child, _col, parent in EXPECTED_FKS:
        assert order.index(parent) < order.index(child), f"{parent} must come before {child}"


def test_dim_date_seed_covers_all_data_dates():
    sql = (SEEDS_DIR / "001_dim_date.sql").read_text(encoding="utf-8")
    # Data runs 2025-03-01 → 2025-06-04 (profiling_report.md)
    assert "DATE '2025-01-01'" in sql and "DATE '2026-12-31'" in sql
    assert "ON CONFLICT (date_key) DO NOTHING" in sql


def test_no_secrets_in_sql_files():
    for f in ordered_sql_files():
        text = f.read_text(encoding="utf-8").lower()
        assert "password" not in text, f.name
