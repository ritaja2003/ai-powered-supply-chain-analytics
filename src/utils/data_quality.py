"""Reusable data-quality checks for the supply chain datasets.

These functions are pure: they take DataFrames and return results without
reading files or printing. That makes them easy to unit-test and to reuse:
Phase 2 profiling uses them now, and Phase 4/5 will use them to validate each
incoming email file before it is loaded into PostgreSQL.
"""
from __future__ import annotations

import logging

import pandas as pd

logger = logging.getLogger(__name__)

# The source files write dates as DD-MM-YYYY (e.g. 17-05-2025).
DATE_FORMAT = "%d-%m-%Y"

# Flag columns as they appear in the raw order-line files (note the spaces).
LINE_FLAG_COLUMNS = {
    "on_time": "On Time",
    "in_full": "In Full",
    "otif": "On Time In Full",
}
# Flag columns as they appear in the raw aggregate (order-level) files.
ORDER_FLAG_COLUMNS = ["on_time", "in_full", "otif"]


# ── Table-level checks ──────────────────────────────────────────────────────

def column_profile(df: pd.DataFrame) -> pd.DataFrame:
    """Return one row per column: dtype, null counts, distinct values, range, sample."""
    rows = []
    for col in df.columns:
        s = df[col]
        numeric = pd.api.types.is_numeric_dtype(s)
        rows.append(
            {
                "column": col,
                "dtype": str(s.dtype),
                "nulls": int(s.isna().sum()),
                "null_pct": round(float(s.isna().mean()) * 100, 2),
                "distinct": int(s.nunique(dropna=True)),
                "min": s.min() if numeric and s.notna().any() else "",
                "max": s.max() if numeric and s.notna().any() else "",
                "sample": ", ".join(map(str, s.dropna().unique()[:3])),
            }
        )
    return pd.DataFrame(rows)


def duplicate_counts(df: pd.DataFrame, key: list[str] | None = None) -> dict[str, int]:
    """Count fully duplicated rows and, if a key is given, duplicated key values.

    A table can have zero duplicate *rows* but still have duplicate *keys*
    (same order_id with different values), which would break a primary key.
    """
    result = {"duplicate_rows": int(df.duplicated().sum())}
    if key:
        result["duplicate_keys"] = int(df.duplicated(subset=key).sum())
    return result


# ── Dates ───────────────────────────────────────────────────────────────────

def date_parse_failures(series: pd.Series, fmt: str = DATE_FORMAT) -> int:
    """Count non-null values that do not match the expected date format."""
    parsed = pd.to_datetime(series, format=fmt, errors="coerce")
    return int((parsed.isna() & series.notna()).sum())


def parse_dates(df: pd.DataFrame, columns: list[str], fmt: str = DATE_FORMAT) -> pd.DataFrame:
    """Return a copy of df with the given columns converted to datetime.

    An explicit format matters: without it, pandas may read 01-03-2025 as
    3 January instead of 1 March.
    """
    out = df.copy()
    for col in columns:
        out[col] = pd.to_datetime(out[col], format=fmt, errors="raise")
    return out


# ── Relationships ───────────────────────────────────────────────────────────

def orphan_keys(child: pd.Series, parent: pd.Series) -> set:
    """Values in child that have no match in parent (would violate a foreign key)."""
    return set(child.dropna().unique()) - set(parent.dropna().unique())


# ── Delivery flags ──────────────────────────────────────────────────────────

def recompute_line_flags(lines: pd.DataFrame) -> pd.DataFrame:
    """Recalculate the delivery flags of each order line from dates and quantities.

    Business rules (order-line level):
      * on time : actual_delivery_date <= agreed_delivery_date
      * in full : delivery_qty >= order_qty
      * otif    : on time AND in full

    Expects agreed/actual delivery dates already parsed to datetime.
    Returns a DataFrame with columns calc_on_time, calc_in_full, calc_otif.
    """
    on_time = (lines["actual_delivery_date"] <= lines["agreed_delivery_date"]).astype(int)
    in_full = (lines["delivery_qty"] >= lines["order_qty"]).astype(int)
    return pd.DataFrame(
        {
            "calc_on_time": on_time,
            "calc_in_full": in_full,
            "calc_otif": on_time & in_full,
        },
        index=lines.index,
    )


def line_flag_mismatches(lines: pd.DataFrame) -> dict[str, int]:
    """Count lines where the supplied flag differs from the recalculated flag."""
    calc = recompute_line_flags(lines)
    return {
        name: int((lines[raw_col] != calc[f"calc_{name}"]).sum())
        for name, raw_col in LINE_FLAG_COLUMNS.items()
    }


def derive_order_flags(lines: pd.DataFrame) -> pd.DataFrame:
    """Roll the supplied line flags up to order level.

    An order is on time / in full / OTIF only if *every* one of its lines is,
    so the order-level value is the minimum across its lines.
    """
    renamed = lines.rename(columns={v: k for k, v in LINE_FLAG_COLUMNS.items()})
    return renamed.groupby("order_id")[ORDER_FLAG_COLUMNS].min()


def aggregate_vs_lines(aggregate: pd.DataFrame, lines: pd.DataFrame) -> dict[str, int]:
    """Compare the aggregate file with order flags derived from the line file.

    Returns counts of orders found in only one file, and per-flag mismatches
    for orders found in both.
    """
    derived = derive_order_flags(lines)
    agg = aggregate.set_index("order_id")[ORDER_FLAG_COLUMNS]
    common = agg.index.intersection(derived.index)
    result = {
        "orders_only_in_aggregate": int(len(agg.index.difference(derived.index))),
        "orders_only_in_lines": int(len(derived.index.difference(agg.index))),
    }
    for flag in ORDER_FLAG_COLUMNS:
        result[f"{flag}_mismatch"] = int((agg.loc[common, flag] != derived.loc[common, flag]).sum())
    return result
