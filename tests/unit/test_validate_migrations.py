"""Unit tests for scripts/validate_migrations.py.

These tests cover the pure logic (URL conversion, drift detection, report
formatting) without touching a real database. The database-touching function,
check_schema_drift(), is exercised end-to-end by the migration-check CI job
against a real fresh Postgres service container rather than mocked here — mocking
compare_metadata() itself would only prove we called a mock correctly, not that
drift detection actually works (see docs/... testing guide).
"""

import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

# scripts/ isn't a Python package, so add it to the path to import validate_migrations
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from validate_migrations import (  # noqa: E402
    format_drift_report,
    get_sync_database_url,
    has_drift,
)


def test_get_sync_database_url_converts_asyncpg_to_psycopg2() -> None:
    """get_sync_database_url() should swap the asyncpg driver for psycopg2."""
    result = get_sync_database_url(
        "postgresql+asyncpg://pathreview:pathreview@localhost:5433/pathreview_dev"
    )
    assert result == "postgresql+psycopg2://pathreview:pathreview@localhost:5433/pathreview_dev"


def test_get_sync_database_url_leaves_other_parts_unchanged() -> None:
    """get_sync_database_url() should not touch user, host, port, or db name."""
    result = get_sync_database_url("postgresql+asyncpg://user:pw@db-host:1234/mydb")
    assert "user:pw@db-host:1234/mydb" in result


def test_has_drift_returns_false_for_empty_diff() -> None:
    """has_drift() should return False when compare_metadata() finds no differences."""
    assert has_drift([]) is False


def test_has_drift_returns_true_for_nonempty_diff() -> None:
    """has_drift() should return True when compare_metadata() finds any difference."""
    diff = [("add_column", None, "reviews", "some_column")]
    assert has_drift(diff) is True


def test_format_drift_report_no_drift() -> None:
    """format_drift_report() should report a clean result for an empty diff."""
    result = format_drift_report([])
    assert "No schema drift detected" in result


def test_format_drift_report_with_drift() -> None:
    """format_drift_report() should list each difference when drift is detected."""
    diff = [("add_column", None, "reviews", "some_column")]
    result = format_drift_report(diff)
    assert "Schema drift detected" in result
    assert "add_column" in result
