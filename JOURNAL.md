## Week 7 — Issue selection

**Issue link:** https://github.com/ascherj/pathreview/issues/129

**Issue title:** Add a database migration validation step to CI that checks all migrations can be applied cleanly

**Tier:** [x] Tier 3

**Problem summary:**
Schema migrations are currently only tested manually by developers before merging a PR, with no automated check in CI. This means a migration that fails to apply cleanly, or that drifts from the SQLAlchemy models, could get merged without anyone catching it until it breaks a later environment. A successful fix adds a CI job that spins up a fresh Postgres instance, runs all Alembic migrations in order, and verifies the resulting schema matches what the SQLAlchemy models expect — likely via a new `scripts/validate_migrations.sh` script and a step added to `.github/workflows/ci.yml`.

**Branch name:** ci/129-migration-validation-check

**Setup confirmation:** [x] App runs locally at localhost:5173

**Cohort ledger:** [ ] Issue added to cohort ledger

<!-- Reproduction note (Week 8): Ran `docker compose down -v && docker compose up -d`
to get a fresh Postgres volume, then `.venv/bin/alembic upgrade head`. Both migrations
(001_initial_schema, 002_add_error_message_to_reviews) applied cleanly with no errors —
confirming migrations are NOT currently broken. The actual gap is in CI: reviewing
.github/workflows/ci.yml shows lint, typecheck, test-unit, test-integration, and frontend
jobs, but none of them run migrations against a fresh database or verify the resulting
schema matches the SQLAlchemy models. A grep for existing drift-check tooling
("alembic check", "autogenerate", "compare") across alembic/ and scripts/ found only a
comment in alembic/env.py referencing autogenerate support — no actual comparison logic
exists. This confirms issue #129's gap is real: nothing in CI would catch a migration
that fails to apply or that drifts from the models. -->

## Week 8 — Reproduction & solution planning

**Reproduction commit link:** [URL of your "docs: reproduce migration validation gap" commit]

**Reproduction summary:**
Confirmed migrations apply cleanly on a fresh Postgres volume, then confirmed via ci.yml that no CI job validates migrations or checks for schema drift — the gap in issue #129 is real.

**PLAN.md link:** https://github.com/47Alain/pathreview/blob/ci/129-migration-validation-check/PLAN.md

**Walkthrough video (recommended):** (optional)

**Blockers or open questions:**
Need to confirm which Alembic drift-check command (`alembic check` vs. `alembic revision --autogenerate --check`) is compatible with the installed version (1.18.5) before writing the validation script in Week 9.

<!-- Reproduction note (Week 8): Ran `docker compose down -v && docker compose up -d`
to get a fresh Postgres volume, then `.venv/bin/alembic upgrade head`. Both migrations
(001_initial_schema, 002_add_error_message_to_reviews) applied cleanly with no errors —
confirming migrations are NOT currently broken. The actual gap is in CI: reviewing
.github/workflows/ci.yml shows lint, typecheck, test-unit, test-integration, and frontend
jobs, but none of them run migrations against a fresh database or verify the resulting
schema matches the SQLAlchemy models. A grep for existing drift-check tooling found only
a comment in alembic/env.py — but on closer inspection, target_metadata = Base.metadata
IS already correctly wired (imported from core/models.py), so drift detection has what
it needs; there's just no CI job actually using it. This confirms issue #129's gap is
real. -->
