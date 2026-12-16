"""Locate the project's SQL files and read table names from the DDL.

Pure functions (no database), so they can be unit tested.
"""

from __future__ import annotations

import re
from pathlib import Path

from src.utils.db import PROJECT_ROOT

SCHEMA_DIR = PROJECT_ROOT / "database" / "schema"
SEEDS_DIR = PROJECT_ROOT / "database" / "seeds"
MIGRATIONS_DIR = PROJECT_ROOT / "database" / "migrations"

_CREATE_TABLE = re.compile(r"^\s*CREATE\s+TABLE\s+(\w+)", re.IGNORECASE | re.MULTILINE)
_ENABLE_RLS = re.compile(
    r"^\s*ALTER\s+TABLE\s+(\w+)\s+ENABLE\s+ROW\s+LEVEL\s+SECURITY", re.IGNORECASE | re.MULTILINE
)


def ordered_sql_files(schema_dir: Path = SCHEMA_DIR, seeds_dir: Path = SEEDS_DIR) -> list[Path]:
    """Schema files first, then seed files, each in file-name order (001_, 002_, ...)."""
    return sorted(schema_dir.glob("*.sql")) + sorted(seeds_dir.glob("*.sql"))


def tables_created(sql: str) -> list[str]:
    """Table names in `CREATE TABLE` statements, in order of appearance."""
    return _CREATE_TABLE.findall(sql)


def tables_with_rls(sql: str) -> list[str]:
    """Table names in `ALTER TABLE ... ENABLE ROW LEVEL SECURITY` statements."""
    return _ENABLE_RLS.findall(sql)


def _tables_in(files: list[Path]) -> list[str]:
    names: list[str] = []
    for path in files:
        names += tables_created(path.read_text(encoding="utf-8"))
    return names


def migration_files(migrations_dir: Path = MIGRATIONS_DIR) -> list[Path]:
    """Changes applied after the baseline schema, in file-name order."""
    return sorted(migrations_dir.glob("*.sql"))


def baseline_tables(schema_dir: Path = SCHEMA_DIR) -> list[str]:
    """Tables created by the baseline schema (database/schema), used by apply_schema."""
    return _tables_in(sorted(schema_dir.glob("*.sql")))


def expected_tables(schema_dir: Path = SCHEMA_DIR, migrations_dir: Path = MIGRATIONS_DIR) -> list[str]:
    """All tables after baseline + migrations (the source of truth for verification)."""
    return baseline_tables(schema_dir) + _tables_in(migration_files(migrations_dir))


def rls_tables(schema_dir: Path = SCHEMA_DIR, migrations_dir: Path = MIGRATIONS_DIR) -> list[str]:
    """All tables that some schema or migration file puts under row level security."""
    names: list[str] = []
    for path in sorted(schema_dir.glob("*.sql")) + migration_files(migrations_dir):
        names += tables_with_rls(path.read_text(encoding="utf-8"))
    return names
