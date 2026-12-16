"""Database connection helper for Supabase (PostgreSQL).

Settings come from environment variables, which are loaded from the local,
git-ignored `.env` file. Nothing secret is ever hardcoded, logged or printed:
`DbSettings.__repr__` masks the password.

Usage:
    from src.utils.db import load_settings, get_engine
    engine = get_engine(load_settings())
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL, Engine

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"

REQUIRED_VARS = (
    "SUPABASE_DB_HOST",
    "SUPABASE_DB_PORT",
    "SUPABASE_DB_NAME",
    "SUPABASE_DB_USER",
    "SUPABASE_DB_PASSWORD",
)

# Values copied unchanged from .env.example. Connecting with them would only
# produce a confusing network error, so we stop early with a clear message.
PLACEHOLDERS = {"change-me", "your-project-ref", "your-pooler-host", "your-app-id"}


class ConfigError(RuntimeError):
    """Raised when database settings are missing or still placeholders."""


@dataclass(frozen=True)
class DbSettings:
    host: str
    port: int
    database: str
    user: str
    password: str = field(repr=False)
    sslmode: str = "require"

    def __repr__(self) -> str:  # never reveal the password
        return (
            f"DbSettings(host={self.host!r}, port={self.port}, database={self.database!r}, "
            f"user={self.user!r}, password='***', sslmode={self.sslmode!r})"
        )


def _is_placeholder(value: str) -> bool:
    return any(p in value for p in PLACEHOLDERS)


def load_settings(env: dict[str, str] | None = None, env_file: Path = ENV_FILE) -> DbSettings:
    """Read and validate DB settings.

    `env` lets tests pass a plain dict. In normal use it is None, so the
    `.env` file is loaded into the process environment first (existing
    environment variables win, `.env` never overrides them).
    """
    if env is None:
        load_dotenv(env_file, override=False)
        env = dict(os.environ)

    missing = [v for v in REQUIRED_VARS if not env.get(v, "").strip()]
    if missing:
        raise ConfigError(
            f"Missing settings: {', '.join(missing)}. "
            f"Copy .env.example to .env and fill them in ({env_file})."
        )

    placeholders = [v for v in REQUIRED_VARS if _is_placeholder(env[v])]
    if placeholders:
        raise ConfigError(
            f"These settings still hold the example value: {', '.join(placeholders)}. "
            "Replace them with the values from Supabase → Connect."
        )

    try:
        port = int(env["SUPABASE_DB_PORT"])
    except ValueError as exc:
        raise ConfigError("SUPABASE_DB_PORT must be a number, e.g. 5432.") from exc

    return DbSettings(
        host=env["SUPABASE_DB_HOST"].strip(),
        port=port,
        database=env["SUPABASE_DB_NAME"].strip(),
        user=env["SUPABASE_DB_USER"].strip(),
        password=env["SUPABASE_DB_PASSWORD"],
        sslmode=env.get("SUPABASE_DB_SSLMODE", "require").strip() or "require",
    )


def build_url(settings: DbSettings) -> URL:
    """Build a SQLAlchemy URL. `URL.create` escapes special characters in the password."""
    return URL.create(
        drivername="postgresql+psycopg2",
        username=settings.user,
        password=settings.password,
        host=settings.host,
        port=settings.port,
        database=settings.database,
        query={"sslmode": settings.sslmode},
    )


def get_engine(settings: DbSettings) -> Engine:
    """Create an engine. `pool_pre_ping` drops dead connections (Supabase closes idle ones)."""
    return create_engine(
        build_url(settings),
        pool_pre_ping=True,
        connect_args={"connect_timeout": 10},
    )
