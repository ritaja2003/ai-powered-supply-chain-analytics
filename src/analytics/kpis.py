"""Supply chain KPIs in Python (pure functions, no database).

Grain rules, the same as the SQL views in database/migrations/004_kpi_views.sql:

  Line level  (one row per order x product):
    line_fill_rate_pct   = lines delivered in full / total lines * 100
    volume_fill_rate_pct = sum(delivery_qty) / sum(order_qty) * 100
  Order level (one row per order; a flag is True only if every line is):
    on_time_pct, in_full_pct, otif_pct = flagged orders / total orders * 100

Values are NOT rounded here; validate_kpis.py compares them with the SQL
values (rounded to 2 decimals) using a tolerance.
"""

from __future__ import annotations

from typing import Sequence

import pandas as pd

ORDER_KPIS = ["total_orders", "orders_on_time", "orders_in_full", "orders_otif",
              "on_time_pct", "in_full_pct", "otif_pct"]
LINE_KPIS = ["total_lines", "lines_in_full", "qty_ordered", "qty_delivered",
             "line_fill_rate_pct", "volume_fill_rate_pct"]


def _groups(df: pd.DataFrame, by: Sequence[str]):
    """Group by `by`, or treat the whole frame as one group when `by` is empty."""
    if by:
        return df.groupby(list(by), sort=True)
    return df.assign(_all=0).groupby("_all")


def _finish(out: pd.DataFrame, by: Sequence[str]) -> pd.DataFrame:
    return out.reset_index(drop=not by)


def _pct(num: pd.Series, den: pd.Series) -> pd.Series:
    return 100.0 * num / den.where(den != 0)


def line_kpis(lines: pd.DataFrame, by: Sequence[str] = ()) -> pd.DataFrame:
    """Line Fill Rate and Volume Fill Rate. Needs columns in_full, order_qty, delivery_qty."""
    g = _groups(lines, by)
    out = pd.DataFrame({
        "total_lines": g.size(),
        "lines_in_full": g["in_full"].sum().astype(int),
        "qty_ordered": g["order_qty"].sum(),
        "qty_delivered": g["delivery_qty"].sum(),
    })
    out["line_fill_rate_pct"] = _pct(out["lines_in_full"], out["total_lines"])
    out["volume_fill_rate_pct"] = _pct(out["qty_delivered"], out["qty_ordered"])
    return _finish(out, by)


def order_kpis(orders: pd.DataFrame, by: Sequence[str] = ()) -> pd.DataFrame:
    """On-Time %, In-Full %, OTIF %. Needs one row per order with on_time, in_full, otif."""
    if orders["order_id"].duplicated().any():
        raise ValueError("order_kpis needs one row per order (got duplicate order_id)")
    g = _groups(orders, by)
    out = pd.DataFrame({
        "total_orders": g.size(),
        "orders_on_time": g["on_time"].sum().astype(int),
        "orders_in_full": g["in_full"].sum().astype(int),
        "orders_otif": g["otif"].sum().astype(int),
    })
    for flag, col in [("on_time", "orders_on_time"), ("in_full", "orders_in_full"), ("otif", "orders_otif")]:
        out[f"{flag}_pct"] = _pct(out[col], out["total_orders"])
    return _finish(out, by)


def kpis(lines: pd.DataFrame, orders: pd.DataFrame, by: Sequence[str] = ()) -> pd.DataFrame:
    """Order-level and line-level KPIs side by side for the same grouping."""
    o, ln = order_kpis(orders, by), line_kpis(lines, by)
    if by:
        return o.merge(ln, on=list(by), how="outer")
    return pd.concat([o, ln], axis=1)


def roll_up_orders(lines: pd.DataFrame, headers: pd.DataFrame) -> pd.DataFrame:
    """Order flags from line flags: an order is on time / in full / OTIF only if all its lines are.

    headers: one row per order (order_id plus any attributes to keep).
    Orders without lines get no flags (NaN), which the caller should treat as an error.
    """
    flags = lines.groupby("order_id")[["on_time", "in_full", "otif"]].min()
    return headers.merge(flags, left_on="order_id", right_index=True, how="left")
