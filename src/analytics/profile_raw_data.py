"""Profile every raw CSV and write a Markdown data-quality report.

Run from the project root:
    python -m src.analytics.profile_raw_data

Output: docs/data_dictionary/profiling_report.md (regenerated on every run).
"""
from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

from src.utils import data_quality as dq

logger = logging.getLogger("profile_raw_data")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW = PROJECT_ROOT / "data" / "raw"
REPORT_PATH = PROJECT_ROOT / "docs" / "data_dictionary" / "profiling_report.md"

LINE_DATES = ["order_placement_date", "agreed_delivery_date", "actual_delivery_date"]


@dataclass
class Dataset:
    """A raw file plus what we expect about it."""
    name: str
    path: Path
    key: list[str]
    date_columns: list[str] = field(default_factory=list)
    df: pd.DataFrame | None = None


DATASETS = [
    Dataset("dim_customers", RAW / "historical/dim_customers.csv", ["customer_id"]),
    Dataset("dim_products", RAW / "historical/dim_products.csv", ["product_id"]),
    Dataset("dim_targets_orders", RAW / "historical/dim_targets_orders.csv", ["customer_id"]),
    Dataset("fact_aggregate (historical)", RAW / "historical/fact_aggregate.csv",
            ["order_id"], ["order_placement_date"]),
    Dataset("fact_order_line (historical)", RAW / "historical/fact_order_line.csv",
            ["order_id", "product_id"], LINE_DATES),
    Dataset("fact_aggregate (india daily)", RAW / "india/fact_aggregate_india_2025-05-17.csv",
            ["order_id"], ["order_placement_date"]),
    Dataset("fact_order_line (india daily)", RAW / "india/fact_order_line_india_2025-05-17.csv",
            ["order_id", "product_id"], LINE_DATES),
    Dataset("fact_aggregate (usa daily)", RAW / "usa/fact_aggregate_usa_2025-05-17.csv",
            ["order_id"], ["order_placement_date"]),
    Dataset("fact_order_line (usa daily)", RAW / "usa/fact_order_line_usa_2025-05-17.csv",
            ["order_id", "product_id"], LINE_DATES),
]

# (aggregate, order lines, expected currency) per batch of facts
FACT_PAIRS = [
    ("historical", "fact_aggregate (historical)", "fact_order_line (historical)", None),
    ("india daily", "fact_aggregate (india daily)", "fact_order_line (india daily)", "INR"),
    ("usa daily", "fact_aggregate (usa daily)", "fact_order_line (usa daily)", "USD"),
]


def md_table(df: pd.DataFrame) -> str:
    """Render a DataFrame as a Markdown table (avoids an extra dependency)."""
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for row in df.itertuples(index=False):
        cells = [str(v).replace("|", "\\|") for v in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def status(ok: bool) -> str:
    return "✅" if ok else "⚠️"


def load_all() -> dict[str, Dataset]:
    loaded = {}
    for ds in DATASETS:
        if not ds.path.exists():
            raise FileNotFoundError(f"Missing raw file: {ds.path.relative_to(PROJECT_ROOT)}")
        ds.df = pd.read_csv(ds.path)
        logger.info("Loaded %-32s %7d rows x %2d cols", ds.name, *ds.df.shape)
        loaded[ds.name] = ds
    return loaded


def section_overview(data: dict[str, Dataset]) -> list[str]:
    rows = []
    for ds in data.values():
        dups = dq.duplicate_counts(ds.df, ds.key)
        bad_dates = sum(dq.date_parse_failures(ds.df[c]) for c in ds.date_columns)
        nulls = int(ds.df.isna().sum().sum())
        ok = nulls == 0 and dups["duplicate_rows"] == 0 and dups["duplicate_keys"] == 0 and bad_dates == 0
        rows.append({
            "file": f"`{ds.path.relative_to(RAW).as_posix()}`",
            "rows": f"{len(ds.df):,}",
            "cols": ds.df.shape[1],
            "key": ", ".join(ds.key),
            "nulls": nulls,
            "dup rows": dups["duplicate_rows"],
            "dup keys": dups["duplicate_keys"],
            "bad dates": bad_dates,
            "ok": status(ok),
        })
    return ["## 1. File overview", "",
            "Dates are parsed with the explicit format `DD-MM-YYYY`. "
            "A duplicate key means the proposed primary key is not unique.", "",
            md_table(pd.DataFrame(rows)), ""]


def section_columns(data: dict[str, Dataset]) -> list[str]:
    out = ["## 2. Column profiles", ""]
    for ds in data.values():
        out += [f"### {ds.name}", "", md_table(dq.column_profile(ds.df)), ""]
    return out


def section_dates(data: dict[str, Dataset]) -> list[str]:
    rows = []
    for _, agg_name, line_name, _ in FACT_PAIRS:
        lines = dq.parse_dates(data[line_name].df, LINE_DATES)
        lead = (lines["agreed_delivery_date"] - lines["order_placement_date"]).dt.days
        delay = (lines["actual_delivery_date"] - lines["agreed_delivery_date"]).dt.days
        rows.append({
            "batch": line_name,
            "placement range": f"{lines.order_placement_date.min():%Y-%m-%d} → "
                               f"{lines.order_placement_date.max():%Y-%m-%d}",
            "agreed lead time (days)": f"{lead.min()}–{lead.max()}",
            "delay distribution (actual − agreed: lines)":
                ", ".join(f"{k:+d}d: {v}" for k, v in delay.value_counts().sort_index().items()),
        })
    return ["## 3. Dates and delivery timing", "",
            "Lead time = agreed − placement date. Delay = actual − agreed delivery date "
            "(negative = early, 0 = on the agreed day).", "",
            md_table(pd.DataFrame(rows)), ""]


def section_relationships(data: dict[str, Dataset]) -> list[str]:
    cust = data["dim_customers"].df["customer_id"]
    prod = data["dim_products"].df["product_id"]
    checks = [("dim_targets_orders.customer_id → dim_customers",
               dq.orphan_keys(data["dim_targets_orders"].df["customer_id"], cust))]
    for _, agg_name, line_name, _ in FACT_PAIRS:
        checks.append((f"{agg_name}.customer_id → dim_customers",
                       dq.orphan_keys(data[agg_name].df["customer_id"], cust)))
        checks.append((f"{line_name}.customer_id → dim_customers",
                       dq.orphan_keys(data[line_name].df["customer_id"], cust)))
        checks.append((f"{line_name}.product_id → dim_products",
                       dq.orphan_keys(data[line_name].df["product_id"], prod)))
    rows = [{"foreign key check": name, "orphans": len(o),
             "examples": ", ".join(map(str, sorted(o)[:5])), "ok": status(not o)}
            for name, o in checks]

    hist_cust = set(data["fact_aggregate (historical)"].df["customer_id"])
    hist_prod = set(data["fact_order_line (historical)"].df["product_id"])
    unused = [
        {"item": "customers with no historical orders", "count": len(set(cust) - hist_cust)},
        {"item": "products never ordered (historical)", "count": len(set(prod) - hist_prod)},
        {"item": "customers without a target row",
         "count": len(set(cust) - set(data["dim_targets_orders"].df["customer_id"]))},
    ]
    return ["## 4. Relationships (foreign keys)", "", md_table(pd.DataFrame(rows)), "",
            md_table(pd.DataFrame(unused)), ""]


def section_flags(data: dict[str, Dataset]) -> list[str]:
    rows, agg_rows = [], []
    for batch, agg_name, line_name, _ in FACT_PAIRS:
        lines = dq.parse_dates(data[line_name].df, LINE_DATES)
        mism = dq.line_flag_mismatches(lines)
        rows.append({"batch": batch, "lines": len(lines),
                     "On Time mismatches": mism["on_time"],
                     "In Full mismatches": mism["in_full"],
                     "OTIF mismatches": mism["otif"],
                     "ok": status(not any(mism.values()))})
        av = dq.aggregate_vs_lines(data[agg_name].df, data[line_name].df)
        agg_rows.append({"batch": batch, **av, "ok": status(not any(av.values()))})
    return ["## 5. Delivery flags: supplied vs recalculated", "",
            "Each line's flags are recalculated from the raw dates and quantities "
            "(on time: actual ≤ agreed; in full: delivered ≥ ordered; OTIF: both) "
            "and compared with the flags supplied in the file.", "",
            md_table(pd.DataFrame(rows)), "",
            "Order-level check: the aggregate file's flags vs. flags rolled up from that "
            "batch's own line flags (an order counts only if every line counts).", "",
            md_table(pd.DataFrame(agg_rows)), ""]


def section_daily(data: dict[str, Dataset]) -> list[str]:
    cust = data["dim_customers"].df[["customer_id", "currency"]]
    hist_orders = set(data["fact_aggregate (historical)"].df["order_id"])
    hist_dates = pd.to_datetime(data["fact_aggregate (historical)"].df["order_placement_date"],
                                format=dq.DATE_FORMAT)
    rows = []
    for batch, agg_name, line_name, currency in FACT_PAIRS[1:]:
        agg = data[agg_name].df
        file_date = data[agg_name].path.stem.rsplit("_", 1)[-1]
        placed = pd.to_datetime(agg["order_placement_date"], format=dq.DATE_FORMAT)
        currencies = agg.merge(cust, on="customer_id", how="left")["currency"].unique()
        rows.append({
            "batch": batch,
            "date in file name": file_date,
            "placement dates in file": ", ".join(sorted(placed.dt.strftime("%Y-%m-%d").unique())),
            "orders already in historical": int(agg["order_id"].isin(hist_orders).sum()),
            "customer currencies": ", ".join(map(str, currencies)),
            "ok": status(list(currencies) == [currency]
                         and not agg["order_id"].isin(hist_orders).any()),
        })
    return ["## 6. Daily email files", "",
            f"Historical data ends on {hist_dates.max():%Y-%m-%d}. A daily file should contain "
            "only new orders, from customers of its own region.", "",
            md_table(pd.DataFrame(rows)), ""]


def section_region(data: dict[str, Dataset]) -> list[str]:
    cust = data["dim_customers"].df
    agg = data["fact_aggregate (historical)"].df.merge(cust, on="customer_id")
    summary = (agg.groupby(["currency", "city"])
               .agg(customers=("customer_id", "nunique"), orders=("order_id", "size"))
               .reset_index())
    return ["## 7. Regional split (historical orders)", "", md_table(summary), ""]


def build_report(data: dict[str, Dataset]) -> str:
    header = [
        "# Raw Data Profiling Report", "",
        f"_Generated by `python -m src.analytics.profile_raw_data` on {date.today():%Y-%m-%d}. "
        "Do not edit by hand: re-run the script instead._", "",
        "Interpretation and decisions: see [profiling_findings.md](profiling_findings.md).", "",
    ]
    sections = [section_overview, section_columns, section_dates, section_relationships,
                section_flags, section_daily, section_region]
    body = []
    for fn in sections:
        logger.info("Running %s", fn.__name__)
        body += fn(data)
    return "\n".join(header + body)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        data = load_all()
        report = build_report(data)
    except (FileNotFoundError, pd.errors.ParserError, ValueError) as exc:
        logger.error("Profiling failed: %s", exc)
        return 1
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report, encoding="utf-8", newline="\n")
    logger.info("Report written to %s", REPORT_PATH.relative_to(PROJECT_ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
