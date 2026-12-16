"""Tests for src/analytics/kpis.py, with numbers small enough to check by hand."""

import pandas as pd
import pytest

from src.analytics import kpis as k
from src.analytics.validate_kpis import compare

# Order A: 2 lines, one short-shipped        -> A is NOT in full, but 1 of 2 lines is.
# Order B: 1 line, in full but late           -> B in full, not on time.
# Order C: 1 line, perfect.
LINES = pd.DataFrame({
    "order_id":     ["A", "A", "B", "C"],
    "market":       ["India", "India", "USA", "USA"],
    "order_qty":    [100, 100, 50, 10],
    "delivery_qty": [100, 80, 50, 10],
    "on_time":      [True, True, False, True],
    "in_full":      [True, False, True, True],
})
LINES["otif"] = LINES["on_time"] & LINES["in_full"]
HEADERS = pd.DataFrame({"order_id": ["A", "B", "C"], "market": ["India", "USA", "USA"]})


def orders():
    return k.roll_up_orders(LINES, HEADERS)


def test_roll_up_needs_every_line():
    o = orders().set_index("order_id")
    assert o.loc["A", "in_full"] == False and o.loc["A", "on_time"] == True  # noqa: E712
    assert o.loc["B", "otif"] == False and o.loc["C", "otif"] == True  # noqa: E712


def test_order_and_line_grain_differ():
    r = k.kpis(LINES, orders()).iloc[0]
    # Line level: 3 of 4 lines in full = 75 %. Order level: 2 of 3 orders in full = 66.67 %.
    assert r["line_fill_rate_pct"] == 75.0
    assert r["in_full_pct"] == pytest.approx(200 / 3)
    assert r["volume_fill_rate_pct"] == pytest.approx(100 * 240 / 260)
    assert r["on_time_pct"] == pytest.approx(200 / 3)
    assert r["otif_pct"] == pytest.approx(100 / 3)
    assert (r["total_orders"], r["total_lines"]) == (3, 4)


def test_grouped_by_market():
    r = k.kpis(LINES, orders(), ["market"]).set_index("market")
    assert r.loc["India", "in_full_pct"] == 0.0          # order A is short
    assert r.loc["India", "line_fill_rate_pct"] == 50.0  # but one of its lines is full
    assert r.loc["USA", "otif_pct"] == 50.0


def test_duplicate_orders_are_refused():
    with pytest.raises(ValueError, match="one row per order"):
        k.order_kpis(pd.concat([orders(), orders()]))


def test_compare_accepts_rounding_and_flags_real_differences():
    py = pd.DataFrame({"market": ["India"], "total_orders": [3], "otif_pct": [100 / 3]})
    assert compare(py, py.assign(otif_pct=33.33), ["market"], "t") == []
    problems = compare(py, py.assign(otif_pct=33.40), ["market"], "t")
    assert problems and "otif_pct" in problems[0]
    assert compare(py, py.assign(total_orders=4), ["market"], "t")
    assert "only on one side" in compare(py, py.assign(market="USA"), ["market"], "t")[0]


def test_compare_checks_text_columns_exactly():
    py = pd.DataFrame({"rank": [1], "customer_name": ["Lidl"], "otif_gap_pts": [-45.126]})
    assert compare(py, py.assign(otif_gap_pts=-45.13), ["rank"], "t") == []
    assert "customer_name" in compare(py, py.assign(customer_name="Wegmans"), ["rank"], "t")[0]
