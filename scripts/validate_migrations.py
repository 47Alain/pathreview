"""Validate that database migrations apply cleanly and match the SQLAlchemy models.

This script is intended to run in CI (see .github/workflows/ci.yml, migration-check
job) against a fresh, throwaway Postgres database that has already had
`alembic upgrade head` run against it. It checks for schema drift between the current
migration state and the SQLAlchemy models defined in core/models.py.

Exit codes:
    0 - No schema drift detected.
    1 - Schema drift detected.
"""

from __future__ import annotations

import sys
from typing import Any, cast


def get_sync_database_url(async_url: str) -> str:
    """Convert an asyncpg SQLAlchemy URL to a sync psycopg2 URL for schema inspection.

    compare_metadata() requires a synchronous connection, but the app (and
    alembic/env.py) use an async engine via asyncpg. This swaps the driver in the URL
    without touching any other part of the connection string.

    Args:
        async_url: A SQLAlchemy URL using the postgresql+asyncpg:// driver.

    Returns:
        The equivalent URL using the postgresql+psycopg2:// driver.
    """
    return async_url.replace("postgresql+asyncpg://", "postgresql+psycopg2://")


def has_drift(diff: list) -> bool:
    """Return True if a compare_metadata() diff indicates schema drift.

    Args:
        diff: The list returned by alembic.autogenerate.compare_metadata().

    Returns:
        True if any differences were found, False if the schema matches the models.
    """
    return len(diff) > 0


def format_drift_report(diff: list) -> str:
    """Format a compare_metadata() diff into a human-readable report.

    Args:
        diff: The list returned by alembic.autogenerate.compare_metadata().

    Returns:
        A multi-line string summarizing the result, safe to print to CI logs.
    """
    if not diff:
        return "No schema drift detected. Migrations match SQLAlchemy models."
    lines = ["Schema drift detected between migrations and models:"]
    for item in diff:
        lines.append(f"  - {item}")
    return "\n".join(lines)


def check_schema_drift(database_url: str) -> list[Any]:
    """Compare the live database schema against Base.metadata and return the diff.

    Imports are done locally (rather than at module load time) to avoid a module-name
    collision: this project's own migrations directory is also named alembic/, which
    can shadow the installed alembic package depending on how sys.path is set up
    (e.g. under pytest). Deferring these imports until the function actually runs
    keeps the pure functions above safe to import and unit test in isolation.

    Args:
        database_url: A sync (psycopg2) SQLAlchemy database URL pointing at a
            database that has already had `alembic upgrade head` run against it.

    Returns:
        A list of differences as returned by alembic.autogenerate.compare_metadata().
        An empty list means the schema matches the models exactly.
    """
    from sqlalchemy import create_engine

    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from core.models import Base

    engine = create_engine(database_url)
    with engine.connect() as connection:
        context = MigrationContext.configure(connection)
        diff = compare_metadata(context, Base.metadata)
    # compare_metadata() is loosely typed as Any by alembic's stubs; cast explicitly
    # so this function's declared return type is honored under strict mypy checking.
    return cast("list[Any]", diff)


def main() -> int:
    """Run the drift check against the configured database and report the result."""
    from core.config import settings

    sync_url = get_sync_database_url(settings.database_url)
    diff = check_schema_drift(sync_url)
    print(format_drift_report(diff))
    return 1 if has_drift(diff) else 0


if __name__ == "__main__":
    sys.exit(main())
