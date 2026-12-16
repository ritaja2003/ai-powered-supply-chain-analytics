"""Unit tests for src/utils/data_quality.py.

Each test uses a tiny hand-made table whose correct answer is known, so a
failure points directly at the broken rule.
"""
import pandas as pd
import pytest

from src.utils import data_quality as dq


@pytest.fixture
def lines():
    """Four order lines covering every flag combination.

    O1: two lines, both on time and in full          -> order OTIF
    O2: line 1 fine, line 2 one day late             -> order not on time
    O3: on time but short-delivered (80 of 100)      -> order not in full
    """
    df = pd.DataFrame({
        "order_id":             ["O1", "O1", "O2", "O2", "O3"],
        "product_id":           [1, 2, 1, 2, 1],
        "order_qty":            [10, 5, 10, 10, 100],
        "delivery_qty":         [10, 5, 10, 10, 80],
        "agreed_delivery_date": ["05-03-2025"] * 5,
        "actual_delivery_date": ["05-03-2025", "04-03-2025", "05-03-2025", "06-03-2025", "05-03-2025"],
        "On Time":              [1, 1, 1, 0, 1],
        "In Full":              [1, 1, 1, 1, 0],
        "On Time In Full":      [1, 1, 1, 0, 0],
    })
    return dq.parse_dates(df, ["agreed_delivery_date", "actual_delivery_date"])


# ── Dates ───────────────────────────────────────────────────────────────────

def test_parse_dates_reads_day_first():
    df = dq.parse_dates(pd.DataFrame({"d": ["01-03-2025"]}), ["d"])
    assert df["d"].iloc[0] == pd.Timestamp("2025-03-01")  # 1 March, not 3 January


def test_date_parse_failures_counts_bad_values_but_not_nulls():
    s = pd.Series(["17-05-2025", "2025-05-17", "31-02-2025", None])
    assert dq.date_parse_failures(s) == 2  # wrong format + impossible date


# ── Table checks ────────────────────────────────────────────────────────────

def test_duplicate_counts_distinguishes_rows_from_keys():
    df = pd.DataFrame({"id": [1, 1, 2, 2], "v": ["a", "a", "b", "c"]})
    assert dq.duplicate_counts(df, ["id"]) == {"duplicate_rows": 1, "duplicate_keys": 2}


def test_column_profile_counts_nulls():
    df = pd.DataFrame({"x": [1, None, 3]})
    row = dq.column_profile(df).iloc[0]
    assert (row["nulls"], row["distinct"], row["min"], row["max"]) == (1, 2, 1.0, 3.0)


def test_orphan_keys():
    assert dq.orphan_keys(pd.Series([1, 2, 9]), pd.Series([1, 2, 3])) == {9}


# ── Flags ───────────────────────────────────────────────────────────────────

def test_recompute_line_flags(lines):
    calc = dq.recompute_line_flags(lines)
    assert calc["calc_on_time"].tolist() == [1, 1, 1, 0, 1]   # early delivery counts as on time
    assert calc["calc_in_full"].tolist() == [1, 1, 1, 1, 0]
    assert calc["calc_otif"].tolist() == [1, 1, 1, 0, 0]


def test_line_flag_mismatches_zero_when_consistent(lines):
    assert dq.line_flag_mismatches(lines) == {"on_time": 0, "in_full": 0, "otif": 0}


def test_line_flag_mismatches_detects_wrong_flag(lines):
    lines.loc[3, "On Time"] = 1  # claims on time, but delivered a day late
    assert dq.line_flag_mismatches(lines)["on_time"] == 1


def test_derive_order_flags_requires_every_line(lines):
    orders = dq.derive_order_flags(lines)
    assert orders.loc["O1"].tolist() == [1, 1, 1]
    assert orders.loc["O2"].tolist() == [0, 1, 0]  # one late line makes the whole order late
    assert orders.loc["O3"].tolist() == [1, 0, 0]


def test_aggregate_vs_lines_detects_missing_orders_and_mismatches(lines):
    aggregate = pd.DataFrame({
        "order_id": ["O1", "O2", "O4"],
        "on_time":  [1, 1, 1],   # O2 wrong: it has a late line
        "in_full":  [1, 1, 1],
        "otif":     [1, 0, 1],
    })
    result = dq.aggregate_vs_lines(aggregate, lines)
    assert result == {
        "orders_only_in_aggregate": 1,  # O4
        "orders_only_in_lines": 1,      # O3
        "on_time_mismatch": 1,          # O2
        "in_full_mismatch": 0,
        "otif_mismatch": 0,
    }
