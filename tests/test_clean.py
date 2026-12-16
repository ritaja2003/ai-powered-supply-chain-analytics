"""Tests for src/transformation/clean.py. No database needed."""

from datetime import date
from decimal import Decimal

import pandas as pd
import pytest

from src.transformation import clean as c
from src.utils.db import PROJECT_ROOT

RAW = PROJECT_ROOT / "data" / "raw"


def read(path):
    """Read a CSV exactly like the loader does: every value as text."""
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def lines_frame(**overrides):
    """One valid order line with the raw CSV headers; override any field."""
    row = {
        "order_id": "O1", "order_placement_date": "17-05-2025", "customer_id": "1",
        "product_id": "10", "order_qty": "100", "agreed_delivery_date": "20-05-2025",
        "actual_delivery_date": "20-05-2025", "delivery_qty": "100",
        "In Full": "1", "On Time": "1", "On Time In Full": "1",
    }
    row.update(overrides)
    return pd.DataFrame([row])


KNOWN_ORDERS = {"O1": (1, "17-05-2025")}


# ── headers ───────────────────────────────────────────────────────────

def test_normalize_headers_maps_every_source_style():
    df = pd.DataFrame(columns=["On Time In Full", "ontime_target%", "price_INR", " customer_id "])
    assert list(c.normalize_headers(df).columns) == [
        "on_time_in_full", "ontime_target_pct", "price_inr", "customer_id"]


# ── dimensions ────────────────────────────────────────────────────────

def test_products_category_is_standardised_and_prices_are_exact():
    raw = pd.DataFrame([{"product_name": "Tea", "product_id": "1", "category": "beverages",
                         "price_INR": "112", "price_USD": "2.5"}])
    assert c.validate_products(raw) == []
    out = c.clean_products(raw).iloc[0]
    assert out["category"] == "Beverages"
    assert out["price_usd"] == Decimal("2.50") and isinstance(out["price_usd"], Decimal)


def test_customers_reject_unknown_currency():
    raw = pd.DataFrame([{"customer_id": "1", "customer_name": "A", "city": "X", "currency": "EUR"}])
    assert any("currency" in p for p in c.validate_customers(raw))


def test_targets_reject_values_outside_0_100_and_unknown_customers():
    raw = pd.DataFrame([{"customer_id": "9", "ontime_target%": "120",
                         "infull_target%": "80", "otif_target%": "70"}])
    problems = c.validate_targets(raw, known_customers={1})
    assert any("outside 0-100" in p for p in problems)
    assert any("unknown customer_id" in p for p in problems)


# ── orders ────────────────────────────────────────────────────────────

def test_orders_must_match_the_market_currency():
    raw = pd.DataFrame([{"order_id": "O1", "customer_id": "1", "order_placement_date": "17-05-2025",
                         "on_time": "1", "in_full": "1", "otif": "1"}])
    assert c.validate_orders(raw, {1: "INR"}, market="India") == []
    problems = c.validate_orders(raw, {1: "USD"}, market="India")
    assert problems and "do not bill in INR" in problems[0]


def test_orders_reject_us_style_dates_and_bad_flags():
    raw = pd.DataFrame([{"order_id": "O1", "customer_id": "1", "order_placement_date": "05/17/2025",
                         "on_time": "yes", "in_full": "1", "otif": "1"}])
    problems = c.validate_orders(raw, {1: "INR"})
    assert any("DD-MM-YYYY" in p for p in problems)
    assert any("not 0 or 1" in p for p in problems)


def test_clean_orders_parses_day_first_and_keeps_supplied_flags():
    raw = pd.DataFrame([{"order_id": "O1", "customer_id": "1", "order_placement_date": "01-03-2025",
                         "on_time": "1", "in_full": "0", "otif": "0"}])
    out = c.clean_orders(raw).iloc[0]
    assert out["order_placement_date"] == date(2025, 3, 1)  # 1 March, not 3 January
    assert (out["src_on_time"], out["src_in_full"], out["src_otif"]) == (True, False, False)


# ── order lines ───────────────────────────────────────────────────────

def test_valid_line_passes():
    assert c.validate_lines(lines_frame(), {1}, {10}, KNOWN_ORDERS) == []


@pytest.mark.parametrize("override, expected", [
    ({"order_qty": "0"}, "order_qty <= 0"),
    ({"delivery_qty": "abc"}, "non-integer value(s) in delivery_qty"),
    ({"product_id": "99"}, "unknown product_id"),
    ({"order_id": "O2"}, "no order header"),
    ({"customer_id": "2"}, "customer_id different from their order"),
    ({"agreed_delivery_date": "16-05-2025"}, "before the order date"),
    ({"actual_delivery_date": ""}, "empty value(s) in actual_delivery_date"),
])
def test_invalid_lines_are_described(override, expected):
    problems = c.validate_lines(lines_frame(**override), {1, 2}, {10}, KNOWN_ORDERS)
    assert any(expected in p for p in problems), problems


def test_missing_column_is_reported_first():
    raw = lines_frame().drop(columns=["delivery_qty"])
    assert c.validate_lines(raw, {1}, {10}, KNOWN_ORDERS) == ["missing columns: delivery_qty"]


def test_staging_column_names_are_accepted_too():
    # Staging tables already use snake_case (on_time_in_full instead of "On Time In Full").
    staged = c.normalize_headers(lines_frame())
    assert c.validate_lines(staged, {1}, {10}, KNOWN_ORDERS) == []


def test_calc_flags_ignore_supplied_flags():
    # Delivered 2 days late and 10 short, but the file claims all 1s (finding F4).
    out = c.clean_lines(lines_frame(actual_delivery_date="22-05-2025", delivery_qty="90"))
    flags = c.calc_line_flags(out).iloc[0]
    assert (flags["on_time"], flags["in_full"], flags["otif"]) == (False, False, False)
    assert out.iloc[0]["src_on_time"]


# ── the real files ────────────────────────────────────────────────────

def test_all_real_files_pass_validation():
    customers = read(RAW / "historical" / "dim_customers.csv")
    products = read(RAW / "historical" / "dim_products.csv")
    assert c.validate_customers(customers) == []
    assert c.validate_products(products) == []
    cust = c.clean_customers(customers)
    known_cust = dict(zip(cust["customer_id"], cust["currency"]))
    known_prod = set(c.clean_products(products)["product_id"])
    assert c.validate_targets(read(RAW / "historical" / "dim_targets_orders.csv"), set(known_cust)) == []

    for agg, lines, market in [
        ("historical/fact_aggregate.csv", "historical/fact_order_line.csv", None),
        ("india/fact_aggregate_india_2025-05-17.csv", "india/fact_order_line_india_2025-05-17.csv", "India"),
        ("usa/fact_aggregate_usa_2025-05-17.csv", "usa/fact_order_line_usa_2025-05-17.csv", "USA"),
    ]:
        orders_raw = read(RAW / agg)
        assert c.validate_orders(orders_raw, known_cust, market) == [], agg
        assert c.validate_lines(read(RAW / lines), set(known_cust), known_prod,
                                c.order_lookup(orders_raw)) == [], lines


def test_india_daily_flag_conflict_is_reproduced():
    # Profiling finding F4: supplied On Time disagrees with the dates on 93 of 226 lines.
    lines = c.clean_lines(read(RAW / "india" / "fact_order_line_india_2025-05-17.csv"))
    calc = c.calc_line_flags(lines)
    assert len(lines) == 226
    assert int((calc["on_time"] != lines["src_on_time"]).sum()) == 93
    assert int((calc["in_full"] != lines["src_in_full"]).sum()) == 0


def test_historical_flags_match_recalculation():
    lines = c.clean_lines(read(RAW / "historical" / "fact_order_line.csv"))
    calc = c.calc_line_flags(lines)
    assert len(lines) == 24195
    assert (calc["otif"] == lines["src_otif"]).all()
