"""Verify the star schema in Supabase actually behaves as designed.

Run from the project root:
    python -m src.db_setup.verify_schema

Checks (structure):
  - every table from database/schema exists, has a primary key and has RLS on
  - every expected foreign key exists
  - fact_order_lines.on_time / in_full / otif are generated columns
  - dim_date holds 730 days, 2025-01-01 -> 2026-12-31

Checks (behaviour), inside a transaction that is ALWAYS rolled back, so no
test data is left behind:
  - a late, short delivery gets on_time = false, in_full = false, otif = false
  - an on-time, full delivery gets all three = true
  - a line with order_qty = 0 is rejected by a CHECK constraint
  - a line for an unknown product is rejected by a foreign key

Also calls stage_file() (Phase 4) with a real daily CSV, then rolls back.

Exit code 0 = all checks pass, 1 = at least one failed.
"""

from __future__ import annotations

import csv
import json
import logging
import sys
from datetime import date

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import DBAPIError, IntegrityError

from src.db_setup.sql_files import expected_tables
from src.utils.db import PROJECT_ROOT, ConfigError, get_engine, load_settings

log = logging.getLogger("verify_schema")

# (child table, child column, parent table) from 001_star_schema.sql
EXPECTED_FKS = {
    ("dim_target_orders", "customer_id", "dim_customers"),
    ("fact_orders_aggregate", "customer_id", "dim_customers"),
    ("fact_orders_aggregate", "order_placement_date", "dim_date"),
    ("fact_order_lines", "order_id", "fact_orders_aggregate"),
    ("fact_order_lines", "product_id", "dim_products"),
    ("fact_order_lines", "customer_id", "dim_customers"),
    ("fact_order_lines", "order_placement_date", "dim_date"),
    ("fx_rates", "rate_date", "dim_date"),
}
GENERATED_FLAGS = {"on_time", "in_full", "otif"}
DIM_DATE_EXPECTED = (730, date(2025, 1, 1), date(2026, 12, 31))

# Test rows use IDs that cannot occur in the real data.
TEST_CUSTOMER, TEST_PRODUCT, TEST_ORDER = -1, -1, "TEST-VERIFY"


class Results:
    def __init__(self) -> None:
        self.failed = 0

    def check(self, ok: bool, label: str, detail: str = "") -> None:
        if ok:
            log.info("PASS  %s", label)
        else:
            self.failed += 1
            log.error("FAIL  %s %s", label, detail)


def check_structure(conn: Connection, r: Results) -> None:
    tables = expected_tables()
    rows = conn.execute(
        text(
            "SELECT c.relname, c.relrowsecurity, "
            "       EXISTS (SELECT 1 FROM pg_constraint p "
            "               WHERE p.conrelid = c.oid AND p.contype = 'p') AS has_pk "
            "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'public' AND c.relkind = 'r'"
        )
    ).all()
    found = {name: (rls, pk) for name, rls, pk in rows}
    for t in tables:
        r.check(t in found, f"table {t} exists")
        if t in found:
            r.check(found[t][1], f"table {t} has a primary key")
            r.check(found[t][0], f"table {t} has row level security enabled")

    fks = set(
        conn.execute(
            text(
                "SELECT tc.table_name, kcu.column_name, ccu.table_name "
                "FROM information_schema.table_constraints tc "
                "JOIN information_schema.key_column_usage kcu "
                "  ON kcu.constraint_name = tc.constraint_name AND kcu.table_schema = tc.table_schema "
                "JOIN information_schema.constraint_column_usage ccu "
                "  ON ccu.constraint_name = tc.constraint_name AND ccu.table_schema = tc.table_schema "
                "WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = 'public'"
            )
        ).all()
    )
    missing = EXPECTED_FKS - {tuple(f) for f in fks}
    r.check(not missing, f"all {len(EXPECTED_FKS)} foreign keys exist", f"missing: {sorted(missing)}")

    generated = set(
        conn.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = 'fact_order_lines' "
                "  AND is_generated = 'ALWAYS'"
            )
        ).scalars()
    )
    r.check(
        GENERATED_FLAGS <= generated,
        "fact_order_lines flags are generated columns",
        f"generated: {sorted(generated)}",
    )

    n, lo, hi = conn.execute(
        text("SELECT COUNT(*), MIN(date_key), MAX(date_key) FROM dim_date")
    ).one()
    r.check(
        (n, lo, hi) == DIM_DATE_EXPECTED,
        "dim_date has 730 days, 2025-01-01 -> 2026-12-31",
        f"got {n} rows, {lo} -> {hi}",
    )


def _line(conn: Connection, product_id: int, agreed: str, actual: str, ordered: int, delivered: int) -> None:
    conn.execute(
        text(
            "INSERT INTO fact_order_lines (order_id, product_id, customer_id, order_placement_date, "
            "  agreed_delivery_date, actual_delivery_date, order_qty, delivery_qty, "
            "  src_on_time, src_in_full, src_otif, source_file) "
            "VALUES (:o, :p, :c, DATE '2025-05-17', CAST(:agreed AS date), CAST(:actual AS date), "
            "        :ordered, :delivered, true, true, true, 'verify_schema')"
        ),
        dict(o=TEST_ORDER, p=product_id, c=TEST_CUSTOMER, agreed=agreed, actual=actual,
             ordered=ordered, delivered=delivered),
    )


def _rejected(conn: Connection, label: str, r: Results, **line) -> None:
    sp = conn.begin_nested()  # savepoint: an expected error must not abort the outer transaction
    try:
        _line(conn, **line)
    except IntegrityError:
        sp.rollback()
        r.check(True, label)
    else:
        sp.rollback()
        r.check(False, label, "(the row was accepted)")


def check_behaviour(conn: Connection, r: Results) -> None:
    trans = conn.begin()
    try:
        conn.execute(text(
            "INSERT INTO dim_customers (customer_id, customer_name, city, currency) "
            "VALUES (:c, 'Verify Test', 'Test City', 'INR')"), {"c": TEST_CUSTOMER})
        conn.execute(text(
            "INSERT INTO dim_products (product_id, product_name, category, price_inr, price_usd) "
            "VALUES (:p, 'Verify Test Product', 'Food', 10, 1)"), {"p": TEST_PRODUCT})
        conn.execute(text(
            "INSERT INTO fact_orders_aggregate (order_id, customer_id, order_placement_date, "
            "  src_on_time, src_in_full, src_otif, source_file) "
            "VALUES (:o, :c, DATE '2025-05-17', true, true, true, 'verify_schema')"),
            {"o": TEST_ORDER, "c": TEST_CUSTOMER})

        market = conn.execute(text(
            "SELECT market FROM dim_customers WHERE customer_id = :c"), {"c": TEST_CUSTOMER}).scalar()
        r.check(market == "India", "dim_customers.market derived from currency (INR -> India)", f"got {market!r}")

        # Late (actual after agreed) and short (90 of 100). Supplied flags say true: they must be ignored.
        _line(conn, TEST_PRODUCT, "2025-05-20", "2025-05-22", 100, 90)
        flags = conn.execute(text(
            "SELECT on_time, in_full, otif FROM fact_order_lines WHERE order_id = :o"),
            {"o": TEST_ORDER}).one()
        r.check(tuple(flags) == (False, False, False),
                "late + short line -> on_time/in_full/otif all false (supplied 'true' ignored)",
                f"got {tuple(flags)}")

        conn.execute(text(
            "UPDATE fact_order_lines SET actual_delivery_date = DATE '2025-05-19', delivery_qty = 100 "
            "WHERE order_id = :o"), {"o": TEST_ORDER})
        flags = conn.execute(text(
            "SELECT on_time, in_full, otif FROM fact_order_lines WHERE order_id = :o"),
            {"o": TEST_ORDER}).one()
        r.check(tuple(flags) == (True, True, True),
                "early + full line -> all flags true (recomputed on update)", f"got {tuple(flags)}")

        conn.execute(text("DELETE FROM fact_order_lines WHERE order_id = :o"), {"o": TEST_ORDER})
        _rejected(conn, "order_qty = 0 is rejected (CHECK)", r,
                  product_id=TEST_PRODUCT, agreed="2025-05-20", actual="2025-05-20", ordered=0, delivered=0)
        _rejected(conn, "unknown product is rejected (FOREIGN KEY)", r,
                  product_id=-999, agreed="2025-05-20", actual="2025-05-20", ordered=10, delivered=10)
    finally:
        trans.rollback()  # always: leave no test data behind
        log.info("Test rows rolled back.")


def check_stage_file(conn: Connection, r: Results) -> None:
    """Call stage_file() exactly as n8n will, with a real daily CSV. Always rolled back."""
    path = PROJECT_ROOT / "data" / "raw" / "india" / "fact_order_line_india_2025-05-17.csv"
    with path.open(newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))  # keys are the raw headers, e.g. "On Time In Full"
    payload = json.dumps(rows)
    # Stage the real rows under a file name that can never be a real delivery
    # (the real name is already in the load log once data is loaded).
    test_name = "fact_order_line_india_1999-01-01.csv"
    call = text("SELECT status, rows_staged, kind, market FROM stage_file(:f, CAST(:rows AS jsonb), 'verify')")

    trans = conn.begin()
    try:
        first = conn.execute(call, {"f": test_name, "rows": payload}).one()
        r.check(tuple(first) == ("staged", len(rows), "order_lines", "India"),
                f"stage_file stages a real file ({len(rows)} India order lines)", f"got {tuple(first)}")

        staged = conn.execute(text(
            "SELECT COUNT(*), COUNT(on_time_in_full), MIN(order_placement_date) "
            "FROM stg_order_lines WHERE source_file = :f"), {"f": test_name}).one()
        r.check(tuple(staged) == (len(rows), len(rows), "17-05-2025"),
                "staged rows keep raw text and map 'On Time In Full' -> on_time_in_full", f"got {tuple(staged)}")

        again = conn.execute(call, {"f": test_name, "rows": payload}).one()
        total = conn.execute(text("SELECT COUNT(*) FROM stg_order_lines WHERE source_file = :f"),
                             {"f": test_name}).scalar()
        r.check(again[0] == "duplicate" and total == len(rows),
                "sending the same file again is a no-op ('duplicate')", f"got {again[0]}, {total} rows")

        sp = conn.begin_nested()
        try:
            conn.execute(call, {"f": "invoice.csv", "rows": payload})
            sp.rollback()
            r.check(False, "unrecognised file name is rejected", "(it was accepted)")
        except DBAPIError:
            sp.rollback()
            r.check(True, "unrecognised file name is rejected")
    finally:
        trans.rollback()
        log.info("stage_file test rolled back.")


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        engine = get_engine(load_settings())
    except ConfigError as exc:
        log.error("%s", exc)
        return 1

    r = Results()
    try:
        with engine.connect() as conn:
            check_structure(conn, r)
            conn.rollback()  # end the implicit read transaction before the test transaction
            check_behaviour(conn, r)
            check_stage_file(conn, r)
    except Exception as exc:
        log.error("Verification stopped: %s", exc)
        return 1
    finally:
        engine.dispose()

    if r.failed:
        log.error("%d check(s) failed.", r.failed)
        return 1
    log.info("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
