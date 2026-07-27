#!/usr/bin/env bash
# Runs all migrations against the configured database and checks for schema drift
# against the SQLAlchemy models. Intended for use in CI (see the migration-check job
# in .github/workflows/ci.yml), but can also be run locally against a fresh
# docker-compose database.
#
# Usage:
#   ./scripts/validate_migrations.sh
#
# Requires DATABASE_URL to be set (see .env.example) and a reachable Postgres instance.

set -euo pipefail

echo "Running migrations..."
alembic upgrade head

echo "Checking for schema drift..."
python scripts/validate_migrations.py
