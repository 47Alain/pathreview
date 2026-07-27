## Week 7 — Issue selection

**Issue link:** https://github.com/ascherj/pathreview/issues/129

**Issue title:** Add a database migration validation step to CI that checks all migrations can be applied cleanly

**Tier:** [x] Tier 3

**Problem summary:**
Schema migrations are currently only tested manually by developers before merging a PR, with no automated check in CI. This means a migration that fails to apply cleanly, or that drifts from the SQLAlchemy models, could get merged without anyone catching it until it breaks a later environment. A successful fix adds a CI job that spins up a fresh Postgres instance, runs all Alembic migrations in order, and verifies the resulting schema matches what the SQLAlchemy models expect — likely via a new `scripts/validate_migrations.sh` script and a step added to `.github/workflows/ci.yml`.

**Branch name:** ci/129-migration-validation-check

**Setup confirmation:** [x] App runs locally at localhost:5173

**Cohort ledger:** [ ] Issue added to cohort ledger
