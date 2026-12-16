"""Apply pending database migrations (changes made after the baseline schema).

Run from the project root:
    python -m src.db_setup.migrate --dry-run   # show applied and pending files
    python -m src.db_setup.migrate             # apply pending files

How it works:
  - Each file in database/migrations/ runs once, in file-name order.
  - Every file runs in its own transaction: if it fails, it is fully
    rolled back and later files are not attempted.
  - Applied files are recorded in the `schema_migrations` table with a
    SHA-256 checksum. If an applied file is later edited, the run stops:
    a migration that already ran must never change. Write a new one instead.

Exit code 0 = up to date, 1 = failure.
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import sys
from pathlib import Path

import psycopg2

from src.db_setup.sql_files import migration_files
from src.utils.db import ConfigError, get_engine, load_settings

log = logging.getLogger("migrate")

TRACKING_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    filename    TEXT        PRIMARY KEY,
    checksum    CHAR(64)    NOT NULL,
    applied_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE schema_migrations ENABLE ROW LEVEL SECURITY;
"""


def checksum(path: Path) -> str:
    """SHA-256 of the file with line endings normalised, so Git's CRLF/LF handling can't change it."""
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def plan(files: list[Path], applied: dict[str, str]) -> tuple[list[Path], list[str]]:
    """Return (pending files, names of applied files whose content has changed)."""
    pending = [f for f in files if f.name not in applied]
    changed = [f.name for f in files if f.name in applied and applied[f.name] != checksum(f)]
    return pending, changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="show the plan without applying")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    try:
        engine = get_engine(load_settings())
    except ConfigError as exc:
        log.error("%s", exc)
        return 1

    files = migration_files()
    try:
        raw = engine.raw_connection()
        try:
            cur = raw.cursor()
            cur.execute(TRACKING_TABLE_SQL)
            raw.commit()
            cur.execute("SELECT filename, checksum FROM schema_migrations")
            applied = dict(cur.fetchall())

            pending, changed = plan(files, applied)
            if changed:
                log.error(
                    "Stopped: already-applied migration(s) were edited: %s. "
                    "Revert the edit and put the change in a new migration file.",
                    ", ".join(changed),
                )
                return 1

            for f in files:
                log.info("%s  %s", "applied" if f.name in applied else "PENDING", f.name)
            if not pending:
                log.info("Database is up to date.")
                return 0
            if args.dry_run:
                log.info("%d pending migration(s). Run without --dry-run to apply.", len(pending))
                return 0

            for f in pending:
                log.info("Applying %s ...", f.name)
                try:
                    cur.execute(f.read_text(encoding="utf-8"))
                    cur.execute(
                        "INSERT INTO schema_migrations (filename, checksum) VALUES (%s, %s)",
                        (f.name, checksum(f)),
                    )
                    raw.commit()
                except psycopg2.Error as exc:
                    raw.rollback()
                    log.error("Failed in %s: %s", f.name, (exc.pgerror or str(exc)).strip())
                    log.error("Rolled back %s. Later migrations were not attempted.", f.name)
                    return 1
                log.info("Applied %s.", f.name)
        finally:
            raw.close()
    except Exception as exc:
        log.error("Could not run migrations: %s", exc)
        return 1
    finally:
        engine.dispose()

    log.info("Done. Next: python -m src.db_setup.verify_schema")
    return 0


if __name__ == "__main__":
    sys.exit(main())
