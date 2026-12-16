"""Create the star schema in Supabase.

Run from the project root:
    python -m src.db_setup.apply_schema --dry-run   # list what would run
    python -m src.db_setup.apply_schema             # run it

Runs database/schema/*.sql, then database/seeds/*.sql, in file-name order and
in ONE transaction: either everything is created or nothing is (a failure
rolls back, so the database is never left half-built).

It refuses to run if any of the tables already exists, so it can never
overwrite or duplicate existing work. Exit code 0 = success, 1 = failure.
"""

from __future__ import annotations

import argparse
import logging
import sys

import psycopg2
from sqlalchemy import text

from src.db_setup.sql_files import PROJECT_ROOT, expected_tables, ordered_sql_files
from src.utils.db import ConfigError, get_engine, load_settings

log = logging.getLogger("apply_schema")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="list the SQL files and exit")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    files = ordered_sql_files()
    tables = expected_tables()
    log.info("SQL files to run, in order:")
    for f in files:
        log.info("  %s", f.relative_to(PROJECT_ROOT).as_posix())
    log.info("Tables to create (%d): %s", len(tables), ", ".join(tables))
    if args.dry_run:
        return 0

    try:
        engine = get_engine(load_settings())
    except ConfigError as exc:
        log.error("%s", exc)
        return 1

    try:
        with engine.connect() as conn:
            existing = conn.execute(
                text(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = 'public' AND table_name = ANY(:names)"
                ),
                {"names": tables},
            ).scalars().all()
        if existing:
            log.error(
                "Stopped: these tables already exist: %s. The schema looks applied already. "
                "Check it with: python -m src.db_setup.verify_schema",
                ", ".join(sorted(existing)),
            )
            return 1

        # Raw psycopg2 connection: it runs a multi-statement file in one call,
        # and with no parameters it leaves any '%' in the SQL untouched.
        raw = engine.raw_connection()
        try:
            cur = raw.cursor()
            for f in files:
                log.info("Running %s ...", f.name)
                try:
                    cur.execute(f.read_text(encoding="utf-8"))
                except psycopg2.Error as exc:
                    raw.rollback()
                    log.error("Failed in %s: %s", f.name, (exc.pgerror or str(exc)).strip())
                    log.error("Rolled back: nothing was created.")
                    return 1
            raw.commit()
        finally:
            raw.close()
    except Exception as exc:  # connection problems, reported without secrets
        log.error("Could not apply schema: %s", exc)
        log.error("Run `python -m src.db_setup.check_connection` first.")
        return 1
    finally:
        engine.dispose()

    log.info("Done: schema created and seeds loaded. Next: python -m src.db_setup.verify_schema")
    return 0


if __name__ == "__main__":
    sys.exit(main())
