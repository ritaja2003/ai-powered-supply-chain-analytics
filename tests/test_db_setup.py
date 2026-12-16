"""Tests for the Phase 3 database setup code. No database connection needed."""

from pathlib import Path

import pytest

from src.db_setup.sql_files import (
    SCHEMA_DIR,
    SEEDS_DIR,
    expected_tables,
    ordered_sql_files,
    tables_created,
    tables_with_rls,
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


def test_expected_tables_match_the_design():
    assert sorted(expected_tables()) == sorted([
        "dim_date", "dim_customers", "dim_products", "dim_target_orders",
        "fact_orders_aggregate", "fact_order_lines", "fx_rates", "etl_file_loads",
    ])


def test_every_table_has_rls_enabled():
    rls = tables_with_rls((SCHEMA_DIR / "002_enable_rls.sql").read_text(encoding="utf-8"))
    assert sorted(rls) == sorted(expected_tables())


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
