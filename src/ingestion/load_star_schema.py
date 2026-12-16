"""Load the star schema: dimensions, historical facts and staged daily files.

Run from the project root:
    python -m src.ingestion.load_star_schema --dry-run   # validate everything, write nothing
    python -m src.ingestion.load_star_schema             # load

Steps (each in its own transaction: all of it is written, or none of it):
  1. Dimensions  data/raw/historical/dim_*.csv  -> dim_customers, dim_products,
                 dim_target_orders (upsert: re-running updates, never duplicates)
  2. Historical  data/raw/historical/fact_*.csv -> fact_orders_aggregate,
                 fact_order_lines (skipped if already loaded)
  3. Daily       files n8n left in staging (etl_file_loads.status = 'staged'),
                 one market+day batch at a time: aggregate + order lines
                 -> 'loaded', or 'rejected' with the reasons in error_message

For every fact batch the loader also:
  * rolls line flags up to order level (an order is on time only if every
    line is), stored in fact_orders_aggregate.on_time / in_full / otif
  * cross-checks the database's generated line flags against Python's own
    calculation (two independent implementations of finding F4); any
    difference aborts the batch, because it would mean a bug
  * counts rows whose supplied flags differ from the recalculated ones
    (etl_file_loads.flag_mismatches)

Exit code 0 = everything loaded or already up to date, 1 = something failed
or was rejected.
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

from src.transformation import clean as c
from src.utils.db import PROJECT_ROOT, ConfigError, get_engine, load_settings

log = logging.getLogger("load_star_schema")

HISTORICAL = PROJECT_ROOT / "data" / "raw" / "historical"
DAILY_NAME = re.compile(r"^fact_(aggregate|order_line)_(india|usa)_(\d{4}-\d{2}-\d{2})\.csv$", re.IGNORECASE)


class Rejected(Exception):
    """A batch failed validation; the message lists the problems."""


@dataclass
class Summary:
    loaded: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    rejected: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)


def read_csv(path: Path) -> pd.DataFrame:
    """Every value as text, blanks kept as '' (clean.py turns them into missing values)."""
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def rows(df: pd.DataFrame) -> list[tuple]:
    """DataFrame -> list of tuples of plain Python values (psycopg2 cannot adapt numpy types)."""
    return [tuple(r.values()) for r in df.to_dict("records")]


def insert(cur, table: str, df: pd.DataFrame, conflict: str = "") -> None:
    cols = ", ".join(df.columns)
    execute_values(cur, f"INSERT INTO {table} ({cols}) VALUES %s {conflict}", rows(df), page_size=1000)


# ── reference data from the database ────────────────────────────────────────

def known_customers(cur) -> dict[int, str]:
    cur.execute("SELECT customer_id, currency FROM dim_customers")
    return dict(cur.fetchall())


def known_products(cur) -> set[int]:
    cur.execute("SELECT product_id FROM dim_products")
    return {r[0] for r in cur.fetchall()}


def loaded_orders(cur, order_ids: list[str]) -> dict[str, tuple[int, str]]:
    """Orders already in the fact table, as order_id -> (customer_id, 'DD-MM-YYYY')."""
    cur.execute(
        "SELECT order_id, customer_id, to_char(order_placement_date, 'DD-MM-YYYY') "
        "FROM fact_orders_aggregate WHERE order_id = ANY(%s)", (order_ids,))
    return {o: (cust, d) for o, cust, d in cur.fetchall()}


def file_status(cur, source_file: str) -> str | None:
    cur.execute("SELECT status FROM etl_file_loads WHERE source_file = %s", (source_file,))
    row = cur.fetchone()
    return row[0] if row else None


def record_file(cur, source_file: str, batch_type: str, market: str | None, n_rows: int,
                status: str, mismatches: int = 0, error: str | None = None) -> None:
    cur.execute(
        """
        INSERT INTO etl_file_loads AS f
            (source_file, batch_type, market, rows_loaded, flag_mismatches, status, error_message, processed_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, now())
        ON CONFLICT (source_file) DO UPDATE SET
            rows_loaded = EXCLUDED.rows_loaded, flag_mismatches = EXCLUDED.flag_mismatches,
            status = EXCLUDED.status, error_message = EXCLUDED.error_message,
            processed_at = EXCLUDED.processed_at
        """,
        (source_file, batch_type, market, n_rows, mismatches, status, error),
    )


# ── step 1: dimensions ──────────────────────────────────────────────────────

def load_dimensions(cur, summary: Summary) -> None:
    customers_raw = read_csv(HISTORICAL / "dim_customers.csv")
    products_raw = read_csv(HISTORICAL / "dim_products.csv")
    targets_raw = read_csv(HISTORICAL / "dim_targets_orders.csv")

    problems = c.validate_customers(customers_raw) + c.validate_products(products_raw)
    if not problems:
        customers = c.clean_customers(customers_raw)
        problems = c.validate_targets(targets_raw, set(customers["customer_id"]))
    if problems:
        raise Rejected("dimensions: " + "; ".join(problems))

    products = c.clean_products(products_raw)
    targets = c.clean_targets(targets_raw)
    insert(cur, "dim_customers", customers,
           "ON CONFLICT (customer_id) DO UPDATE SET customer_name = EXCLUDED.customer_name, "
           "city = EXCLUDED.city, currency = EXCLUDED.currency")
    insert(cur, "dim_products", products,
           "ON CONFLICT (product_id) DO UPDATE SET product_name = EXCLUDED.product_name, "
           "category = EXCLUDED.category, price_inr = EXCLUDED.price_inr, price_usd = EXCLUDED.price_usd")
    insert(cur, "dim_target_orders", targets,
           "ON CONFLICT (customer_id) DO UPDATE SET ontime_target_pct = EXCLUDED.ontime_target_pct, "
           "infull_target_pct = EXCLUDED.infull_target_pct, otif_target_pct = EXCLUDED.otif_target_pct")
    for name, df in [("dim_customers.csv", customers), ("dim_products.csv", products),
                     ("dim_targets_orders.csv", targets)]:
        record_file(cur, name, "historical", None, len(df), "loaded")
    log.info("Dimensions: %d customers, %d products, %d targets upserted.",
             len(customers), len(products), len(targets))
    summary.loaded += ["dim_customers.csv", "dim_products.csv", "dim_targets_orders.csv"]


# ── steps 2-3: one fact batch (aggregate file + order-line file) ────────────

@dataclass
class FactBatch:
    label: str                 # for log messages
    orders_file: str
    lines_file: str
    orders_raw: pd.DataFrame
    lines_raw: pd.DataFrame
    batch_type: str            # 'historical' or 'daily'
    market: str | None         # None for historical (both markets)


def validate_batch(cur, b: FactBatch) -> list[str]:
    customers = known_customers(cur)
    problems = [f"{b.orders_file}: {p}" for p in c.validate_orders(b.orders_raw, customers, b.market)]
    if problems:
        return problems

    batch_orders = c.order_lookup(b.orders_raw)
    already = loaded_orders(cur, list(batch_orders))
    if already:
        problems.append(f"{b.orders_file}: {len(already)} order_id(s) already loaded, e.g. {sorted(already)[:3]}")

    lines_norm = c.normalize_headers(b.lines_raw)
    line_order_ids = set(lines_norm["order_id"].dropna().str.strip()) if "order_id" in lines_norm else set()
    without_lines = set(batch_orders) - line_order_ids
    if without_lines:
        problems.append(f"{b.orders_file}: {len(without_lines)} order(s) have no lines in {b.lines_file}")

    problems += [f"{b.lines_file}: {p}" for p in c.validate_lines(
        b.lines_raw, set(customers), known_products(cur), batch_orders)]
    return problems


def load_batch(cur, b: FactBatch) -> tuple[int, int]:
    """Insert one validated batch. Returns (line flag mismatches, order flag mismatches)."""
    orders = c.clean_orders(b.orders_raw)
    lines = c.clean_lines(b.lines_raw)
    orders["source_file"] = b.orders_file
    lines["source_file"] = b.lines_file

    insert(cur, "fact_orders_aggregate", orders)  # flags NULL until the roll-up below
    insert(cur, "fact_order_lines", lines)        # on_time/in_full/otif generated by PostgreSQL
    order_ids = orders["order_id"].tolist()

    cur.execute(
        """
        UPDATE fact_orders_aggregate a
           SET on_time = r.on_time, in_full = r.in_full, otif = r.otif
          FROM (SELECT order_id, bool_and(on_time) AS on_time, bool_and(in_full) AS in_full,
                       bool_and(otif) AS otif
                  FROM fact_order_lines WHERE order_id = ANY(%s) GROUP BY order_id) r
         WHERE a.order_id = r.order_id
        """,
        (order_ids,),
    )
    if cur.rowcount != len(orders):
        raise RuntimeError(f"{b.label}: roll-up updated {cur.rowcount} orders, expected {len(orders)}")

    # Cross-check: database flags (generated columns) vs Python's calculation.
    cur.execute("SELECT order_id, product_id, on_time, in_full, otif FROM fact_order_lines "
                "WHERE order_id = ANY(%s)", (order_ids,))
    db = pd.DataFrame(cur.fetchall(), columns=["order_id", "product_id", "on_time", "in_full", "otif"])
    py = pd.concat([lines[["order_id", "product_id"]], c.calc_line_flags(lines)], axis=1)
    both = py.merge(db, on=["order_id", "product_id"], suffixes=("_py", "_db"))
    disagree = sum(int((both[f"{f}_py"] != both[f"{f}_db"]).sum()) for f in ("on_time", "in_full", "otif"))
    if len(both) != len(lines) or disagree:
        raise RuntimeError(f"{b.label}: Python and PostgreSQL flags disagree on {disagree} value(s)")

    cur.execute(
        "SELECT count(*) FILTER (WHERE (on_time, in_full, otif) IS DISTINCT FROM (src_on_time, src_in_full, src_otif)) "
        "FROM fact_order_lines WHERE order_id = ANY(%s)", (order_ids,))
    line_mismatches = cur.fetchone()[0]
    cur.execute(
        "SELECT count(*) FILTER (WHERE (on_time, in_full, otif) IS DISTINCT FROM (src_on_time, src_in_full, src_otif)) "
        "FROM fact_orders_aggregate WHERE order_id = ANY(%s)", (order_ids,))
    order_mismatches = cur.fetchone()[0]

    record_file(cur, b.orders_file, b.batch_type, b.market, len(orders), "loaded", order_mismatches)
    record_file(cur, b.lines_file, b.batch_type, b.market, len(lines), "loaded", line_mismatches)
    return line_mismatches, order_mismatches


def run_batch(conn, b: FactBatch, summary: Summary, dry_run: bool) -> None:
    cur = conn.cursor()
    problems = validate_batch(cur, b)
    if problems:
        for p in problems:
            log.error("%s: %s", b.label, p)
        summary.rejected += [b.orders_file, b.lines_file]
        if not dry_run:
            conn.rollback()
            msg = "; ".join(problems)[:4000]
            for f, df in [(b.orders_file, b.orders_raw), (b.lines_file, b.lines_raw)]:
                record_file(cur, f, b.batch_type, b.market, len(df), "rejected", error=msg)
            conn.commit()
        return
    if dry_run:
        log.info("%s: valid (%d orders, %d lines). Dry run: not loaded.", b.label, len(b.orders_raw), len(b.lines_raw))
        conn.rollback()
        return
    try:
        line_mm, order_mm = load_batch(cur, b)
        conn.commit()
    except Exception as exc:
        conn.rollback()
        log.error("%s: load failed and was rolled back: %s", b.label, exc)
        summary.failed += [b.orders_file, b.lines_file]
        return
    log.info("%s: loaded %d orders and %d lines. Supplied flags differ from recalculated on "
             "%d line(s) and %d order(s).", b.label, len(b.orders_raw), len(b.lines_raw), line_mm, order_mm)
    summary.loaded += [b.orders_file, b.lines_file]


# ── step 2: historical ──────────────────────────────────────────────────────

def historical_batch(conn, summary: Summary) -> FactBatch | None:
    cur = conn.cursor()
    statuses = {file_status(cur, f) for f in ("fact_aggregate.csv", "fact_order_line.csv")}
    conn.rollback()
    if statuses == {"loaded"}:
        log.info("Historical facts already loaded: skipped.")
        summary.skipped += ["fact_aggregate.csv", "fact_order_line.csv"]
        return None
    return FactBatch(
        label="historical", orders_file="fact_aggregate.csv", lines_file="fact_order_line.csv",
        orders_raw=read_csv(HISTORICAL / "fact_aggregate.csv"),
        lines_raw=read_csv(HISTORICAL / "fact_order_line.csv"),
        batch_type="historical", market=None)


# ── step 3: staged daily files ──────────────────────────────────────────────

def staged_text(cur, table: str, source_file: str) -> pd.DataFrame:
    """Staged rows exactly as n8n stored them (text), minus the bookkeeping columns."""
    cur.execute(f"SELECT * FROM {table} WHERE source_file = %s ORDER BY stg_id", (source_file,))
    names = [d[0] for d in cur.description]
    df = pd.DataFrame(cur.fetchall(), columns=names, dtype=object)
    return df.drop(columns=["stg_id", "source_file", "gmail_message_id", "staged_at"]).fillna("")


def daily_batches(conn, summary: Summary) -> list[FactBatch]:
    cur = conn.cursor()
    cur.execute("SELECT source_file FROM etl_file_loads WHERE status = 'staged' ORDER BY source_file")
    staged = [r[0] for r in cur.fetchall()]
    groups: dict[tuple[str, str], dict[str, str]] = {}
    for f in staged:
        m = DAILY_NAME.match(f)
        if not m:
            log.error("Staged file with unexpected name ignored: %s", f)
            continue
        kind, market, day = m.group(1).lower(), m.group(2).lower(), m.group(3)
        groups.setdefault((market, day), {})[kind] = f

    batches = []
    for (market, day), files in sorted(groups.items()):
        label = f"daily {market} {day}"
        if set(files) != {"aggregate", "order_line"}:
            log.warning("%s: waiting for its other file (have only %s). Left staged.", label, list(files.values()))
            summary.skipped += list(files.values())
            continue
        batches.append(FactBatch(
            label=label, orders_file=files["aggregate"], lines_file=files["order_line"],
            orders_raw=staged_text(cur, "stg_orders_aggregate", files["aggregate"]),
            lines_raw=staged_text(cur, "stg_order_lines", files["order_line"]),
            batch_type="daily", market="India" if market == "india" else "USA"))
    conn.rollback()
    if not batches:
        log.info("No complete daily batches waiting in staging.")
    return batches


# ── main ────────────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="validate everything, write nothing")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    try:
        engine = get_engine(load_settings())
    except ConfigError as exc:
        log.error("%s", exc)
        return 1

    summary = Summary()
    try:
        conn = engine.raw_connection()
        try:
            cur = conn.cursor()
            try:
                load_dimensions(cur, summary)
                if args.dry_run:
                    log.info("Dimensions valid (dry run: rolled back after the check).")
                    conn.rollback()
                    summary.loaded.clear()
                else:
                    conn.commit()
            except Rejected as exc:
                conn.rollback()
                log.error("%s", exc)
                log.error("Stopped: facts need valid dimensions.")
                return 1

            batches = [b for b in [historical_batch(conn, summary)] if b] + daily_batches(conn, summary)
            for b in batches:
                if args.dry_run:
                    # Facts are checked against the dimensions. In a dry run those were
                    # rolled back, so load them again inside this (rolled-back) transaction.
                    load_dimensions(cur, Summary())
                run_batch(conn, b, summary, args.dry_run)
            conn.rollback()
        finally:
            conn.close()
    except psycopg2.Error as exc:
        log.error("Database error: %s", (exc.pgerror or str(exc)).strip())
        return 1
    finally:
        engine.dispose()

    log.info("Summary: %d file(s) loaded, %d skipped, %d rejected, %d failed.",
             len(summary.loaded), len(summary.skipped), len(summary.rejected), len(summary.failed))
    for kind in ("rejected", "failed"):
        for f in getattr(summary, kind):
            log.error("  %s: %s", kind, f)
    return 1 if (summary.rejected or summary.failed) else 0


if __name__ == "__main__":
    sys.exit(main())
