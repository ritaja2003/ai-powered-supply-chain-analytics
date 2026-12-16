"""Check that Python can reach the Supabase database.

Run from the project root:
    python -m src.db_setup.check_connection

Prints the server version, database, user and the tables in the `public`
schema. It never prints the password. Exit code 0 = connected, 1 = failed.
"""

from __future__ import annotations

import logging
import sys

from sqlalchemy import text
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from src.utils.db import ConfigError, get_engine, load_settings

log = logging.getLogger("check_connection")

HINTS = (
    "Common causes:\n"
    "  - Wrong host/user: copy them from Supabase → Connect → 'Session pooler'.\n"
    "    With the pooler, the user looks like postgres.<project-ref>.\n"
    "  - Wrong password: reset it in Supabase → Project Settings → Database.\n"
    "  - Network: the 'Direct connection' host needs IPv6; the pooler works on IPv4.\n"
    "  - Project paused: free projects pause after inactivity; restore it in the dashboard."
)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        settings = load_settings()
    except ConfigError as exc:
        log.error("%s", exc)
        return 1

    log.info("Connecting to %s:%s as %s ...", settings.host, settings.port, settings.user)
    engine = get_engine(settings)
    try:
        with engine.connect() as conn:
            row = conn.execute(
                text("SELECT version(), current_database(), current_user")
            ).one()
            tables = conn.execute(
                text(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
                    "ORDER BY table_name"
                )
            ).scalars().all()
    except OperationalError as exc:
        # The driver message can echo connection details but not the password.
        log.error("Could not connect: %s", str(exc.orig).strip())
        log.error(HINTS)
        return 1
    except SQLAlchemyError as exc:
        log.error("Database error: %s", exc)
        return 1
    finally:
        engine.dispose()

    log.info("Connected.")
    log.info("Server:   %s", row[0].split(",")[0])
    log.info("Database: %s   User: %s", row[1], row[2])
    log.info("Tables in public schema (%d): %s", len(tables), ", ".join(tables) or "(none yet)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
