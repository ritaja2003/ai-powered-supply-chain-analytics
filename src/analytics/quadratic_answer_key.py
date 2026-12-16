"""Answer key for the Quadratic AI questions (Phase 8).

Run from the project root:
    python -m src.analytics.quadratic_answer_key

Each question is answered twice and the two answers must agree:
  * SQL  : queries on v_fact_summary / v_line_facts / v_kpi_by_customer in Supabase
  * Python: the raw CSVs (own flags, own roll-up, own order values), with only
            the exchange rates read from fx_rates (they exist nowhere else)

The agreed answers are written to reports/quadratic/answer_key.md, together
with the prompts to paste into Quadratic. Quadratic's answers are then checked
against this file. Exit code 1 if SQL and Python disagree anywhere.
"""

from __future__ import annotations

import logging
import sys
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

from src.analytics import kpis as k
from src.analytics.validate_kpis import compare, md_table, python_frames, read
from src.transformation import clean as c
from src.utils.db import PROJECT_ROOT, ConfigError, get_engine, load_settings

log = logging.getLogger("quadratic_answer_key")
REPORT = PROJECT_ROOT / "reports" / "quadratic" / "answer_key.md"
CENT = Decimal("0.01")


# ── Python side ─────────────────────────────────────────────────────────

def python_lines(fx: dict[date, Decimal]) -> tuple[pd.DataFrame, pd.DataFrame]:
    lines, orders = python_frames()
    cust = c.clean_customers(read("historical/dim_customers.csv"))
    prod = c.clean_products(read("historical/dim_products.csv"))
    lines = lines.merge(prod, on="product_id").merge(cust, on="customer_id")
    missing = set(lines.loc[lines["currency"] == "USD", "order_placement_date"]) - set(fx)
    if missing:
        raise ValueError(f"{len(missing)} USD order date(s) without an exchange rate")

    def value(row, qty: int) -> Decimal:
        if row.currency == "INR":
            return row.price_inr * qty
        return (row.price_usd * fx[row.order_placement_date] * qty).quantize(CENT, ROUND_HALF_UP)

    lines["undelivered_qty"] = (lines["order_qty"] - lines["delivery_qty"]).clip(lower=0)
    lines["total_amount_inr"] = [value(r, r.order_qty) for r in lines.itertuples()]
    lines["undelivered_amount_inr"] = [value(r, r.undelivered_qty) for r in lines.itertuples()]
    lines["delay_days"] = [max((a - g).days, 0) for a, g in
                           zip(lines["actual_delivery_date"], lines["agreed_delivery_date"])]
    return lines, orders


def py_top_customers(lines, orders, market=None) -> pd.DataFrame:
    sel = lines if market is None else lines[lines["market"] == market]
    value = sel.groupby(["customer_id", "customer_name", "city", "market"])["total_amount_inr"].sum().reset_index()
    value = value.rename(columns={"total_amount_inr": "order_value_inr"})
    ok = k.order_kpis(orders, ["customer_id"])[["customer_id", "otif_pct", "in_full_pct", "on_time_pct"]]
    top = value.merge(ok, on="customer_id").sort_values("order_value_inr", ascending=False).head(5)
    return top.reset_index(drop=True).rename_axis("rank").reset_index().assign(rank=lambda d: d["rank"] + 1)


def py_loss(lines, by) -> pd.DataFrame:
    g = (lines.groupby(by) if by else lines.assign(_a=0).groupby("_a"))
    out = pd.DataFrame({
        "undelivered_qty": g["undelivered_qty"].sum(),
        "undelivered_amount_inr": g["undelivered_amount_inr"].sum(),
        "total_amount_inr": g["total_amount_inr"].sum(),
    })
    out["loss_share_pct"] = 100 * out["undelivered_amount_inr"].astype(float) / out["total_amount_inr"].astype(float)
    return out.reset_index(drop=not by)


def py_otif_gaps(orders) -> pd.DataFrame:
    cust = c.clean_customers(read("historical/dim_customers.csv"))
    tgt = c.clean_targets(read("historical/dim_targets_orders.csv"))
    o = k.order_kpis(orders, ["customer_id"]).merge(cust, on="customer_id").merge(tgt, on="customer_id")
    o["otif_target_pct"] = o["otif_target_pct"].astype(float)
    o["market"] = o["currency"].map({"INR": "India", "USD": "USA"})
    o["otif_gap_pts"] = o["otif_pct"] - o["otif_target_pct"]
    top = o.sort_values(["otif_gap_pts", "customer_id"]).head(5).reset_index(drop=True)
    top.insert(0, "rank", range(1, len(top) + 1))
    return top[["rank", "customer_id", "customer_name", "market", "total_orders",
                "otif_pct", "otif_target_pct", "otif_gap_pts"]]


def py_delay(lines) -> pd.DataFrame:
    late = lines[lines["delay_days"] > 0]
    rows = []
    for market, d in [("All", late)] + sorted(late.groupby("market")):
        rows.append({"market": market, "late_lines": len(d),
                     "delay_days_avg": d["delay_days"].mean(), "delay_days_max": int(d["delay_days"].max())})
    return pd.DataFrame(rows)


# ── SQL side ────────────────────────────────────────────────────────────

TOP_SQL = """
SELECT row_number() OVER (ORDER BY sum(s.total_amount_inr) DESC) AS rank,
       s.customer_id, s.customer_name, s.city, s.market,
       sum(s.total_amount_inr) AS order_value_inr, k.otif_pct, k.in_full_pct, k.on_time_pct
FROM v_fact_summary s JOIN v_kpi_by_customer k USING (customer_id)
{where}
GROUP BY s.customer_id, s.customer_name, s.city, s.market, k.otif_pct, k.in_full_pct, k.on_time_pct
ORDER BY order_value_inr DESC LIMIT 5"""

LOSS_SQL = """
SELECT {cols} sum(undelivered_qty) AS undelivered_qty,
       sum(undelivered_amount_inr) AS undelivered_amount_inr,
       sum(total_amount_inr) AS total_amount_inr,
       round(100.0 * sum(undelivered_amount_inr) / sum(total_amount_inr), 2) AS loss_share_pct
FROM v_fact_summary {group}"""

QUERIES = {
    "kpis": ("SELECT * FROM v_kpi_overall", []),
    "top_customers": (TOP_SQL.format(where=""), ["rank"]),
    "top_customers_india": (TOP_SQL.format(where="WHERE s.market = 'India'"), ["rank"]),
    "loss_total": (LOSS_SQL.format(cols="", group=""), []),
    "loss_by_market": (LOSS_SQL.format(cols="market,", group="GROUP BY market ORDER BY market"), ["market"]),
    "loss_by_category": (LOSS_SQL.format(cols="category,", group="GROUP BY category ORDER BY category"), ["category"]),
    "otif_gaps": ("""
        SELECT row_number() OVER (ORDER BY otif_gap_pts, customer_id) AS rank, customer_id, customer_name, market,
               total_orders, otif_pct, otif_target_pct, otif_gap_pts
        FROM v_kpi_by_customer ORDER BY otif_gap_pts, customer_id LIMIT 5""", ["rank"]),
    "in_full_by_category": ("""
        SELECT category, count(*) AS total_lines, count(*) FILTER (WHERE in_full) AS lines_in_full,
               round(100.0 * count(*) FILTER (WHERE in_full) / count(*), 2) AS line_fill_rate_pct,
               round(100.0 * sum(delivery_qty) / sum(order_qty), 2) AS volume_fill_rate_pct
        FROM v_line_facts GROUP BY category ORDER BY line_fill_rate_pct""", ["category"]),
    "delay": ("""
        SELECT 'All' AS market, count(*) AS late_lines, round(avg(delay_days), 2) AS delay_days_avg,
               max(delay_days) AS delay_days_max FROM v_fact_summary WHERE delay_days > 0
        UNION ALL
        SELECT market, count(*), round(avg(delay_days), 2), max(delay_days)
        FROM v_fact_summary WHERE delay_days > 0 GROUP BY market""", ["market"]),
}


# ── report ──────────────────────────────────────────────────────────────

PROMPTS = {
    "kpis": "Create the following KPIs: Total Order Lines, Line Fill Rate, Volume Fill Rate, Total Orders, "
            "On Time Delivery %, In Full Delivery %, On Time In Full %.",
    "top_customers": "Show me top 5 customers based on order value and their OTIF %, IF %, OT %. "
                     "Also add the customer name, customer ID and city in the table.",
    "top_customers_india": "Show me top 5 customers in India based on order value and their OTIF %, IF %, OT %. "
                           "Also add the customer name, customer ID and city in the table.",
    "loss": "Quantify the revenue loss attributed to undelivered orders.",
    "otif_gaps": "Identify customers with the most significant On-Time, In Full (OTIF) discrepancies.",
    "in_full_by_category": "Determine product categories that exhibit low 'In Full' delivery rates.",
    "delay": "Calculate the average delay time for late deliveries.",
}


def _fmt(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in out.columns:
        if out[col].map(lambda v: isinstance(v, Decimal)).any():
            out[col] = out[col].astype(float)
    return out


def write_report(sql: dict[str, pd.DataFrame]) -> None:
    s = {name: _fmt(df) for name, df in sql.items()}
    ov = s["kpis"].iloc[0]
    kpi_rows = pd.DataFrame({
        "KPI": ["Total Order Lines", "Line Fill Rate %", "Volume Fill Rate %", "Total Orders",
                "On Time Delivery %", "In Full Delivery %", "On Time In Full %"],
        "Expected": [f"{int(ov.total_lines):,}", f"{ov.line_fill_rate_pct:.2f}", f"{ov.volume_fill_rate_pct:.2f}",
                     f"{int(ov.total_orders):,}", f"{ov.on_time_pct:.2f}", f"{ov.in_full_pct:.2f}", f"{ov.otif_pct:.2f}"],
    })
    loss = pd.concat([s["loss_total"].assign(scope="All"), s["loss_by_market"].rename(columns={"market": "scope"}),
                      s["loss_by_category"].rename(columns={"category": "scope"})])
    loss = loss[["scope", "undelivered_qty", "undelivered_amount_inr", "total_amount_inr", "loss_share_pct"]]

    text = f"""# Quadratic AI: prompts and answer key

Generated by `python -m src.analytics.quadratic_answer_key` on {date.today().isoformat()}.
Every expected answer was computed twice (SQL views in Supabase and Python from the raw
CSVs) and both agree. Use it to check Quadratic's answers.

**Data source for Quadratic:** connection to Supabase as the read-only login, table
`v_fact_summary` (one row per order line, order value in INR; USA prices converted at the
USD->INR rate of the order date). Order-level KPIs need one row per order: in Quadratic,
roll lines up per `order_id` (an order is on time / in full only if every line is), or
use `v_kpi_overall` / `v_kpi_by_customer`.

**Definitions used:** order value = price x order_qty (in INR). Revenue loss = undelivered
quantity (order_qty - delivery_qty, if positive) x unit price. Delay = actual minus agreed
delivery date, for late lines only.

## 1. KPIs
> {PROMPTS['kpis']}

{md_table(kpi_rows)}

## 2. Top 5 customers by order value
> {PROMPTS['top_customers']}

{md_table(s['top_customers'])}

## 3. Top 5 customers in India by order value
> {PROMPTS['top_customers_india']}

{md_table(s['top_customers_india'])}

## 4. Revenue loss from undelivered quantity
> {PROMPTS['loss']}

{md_table(loss)}

## 5. Largest OTIF gaps against target
> {PROMPTS['otif_gaps']}

Gap = OTIF % minus the customer's OTIF target, in percentage points.

{md_table(s['otif_gaps'])}

## 6. In-Full rate by product category (line level)
> {PROMPTS['in_full_by_category']}

Order-level In-Full % cannot be split by category (an order can contain several categories),
so this uses lines: share of lines delivered in full. Sorted lowest first.

{md_table(s['in_full_by_category'])}

## 7. Average delay of late deliveries (line level)
> {PROMPTS['delay']}

{md_table(s['delay'])}
"""
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(text, encoding="utf-8", newline="\n")


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        engine = get_engine(load_settings())
    except ConfigError as exc:
        log.error("%s", exc)
        return 1
    try:
        with engine.connect() as conn:
            fx_rows = pd.read_sql("SELECT rate_date, rate FROM fx_rates WHERE base_currency = 'USD' "
                                  "AND quote_currency = 'INR'", conn, coerce_float=False)
            sql = {name: pd.read_sql(q, conn) for name, (q, _) in QUERIES.items()}
    finally:
        engine.dispose()
    fx = dict(zip(fx_rows["rate_date"], fx_rows["rate"]))

    lines, orders = python_lines(fx)
    py = {
        "kpis": k.kpis(lines, orders),
        "top_customers": py_top_customers(lines, orders),
        "top_customers_india": py_top_customers(lines, orders, "India"),
        "loss_total": py_loss(lines, []),
        "loss_by_market": py_loss(lines, ["market"]),
        "loss_by_category": py_loss(lines, ["category"]),
        "otif_gaps": py_otif_gaps(orders),
        "in_full_by_category": k.line_kpis(lines, ["category"])[
            ["category", "total_lines", "lines_in_full", "line_fill_rate_pct", "volume_fill_rate_pct"]],
        "delay": py_delay(lines),
    }
    problems = []
    for name, (_, keys) in QUERIES.items():
        found = compare(py[name], sql[name], keys, name)
        problems += found
        log.info("%-20s %s", name, "MATCH" if not found else "MISMATCH")
    if problems:
        for p in problems:
            log.error("%s", p)
        return 1
    write_report(sql)
    log.info("SQL and Python agree on every answer. Answer key: %s", REPORT.relative_to(PROJECT_ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
