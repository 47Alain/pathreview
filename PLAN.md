## Solution plan

**Issue:** #129 — Add a database migration validation step to CI that checks all migrations can be applied cleanly (https://github.com/ascherj/pathreview/issues/129)

### Understand
Migrations currently work fine when run manually — I confirmed this by wiping the local
Postgres volume (`docker compose down -v && docker compose up -d`) and running
`.venv/bin/alembic upgrade head`, which applied both existing migrations
(`001_initial_schema`, `002_add_error_message_to_reviews`) cleanly. The actual problem
is that nothing verifies this automatically. Reviewing `.github/workflows/ci.yml` shows
five jobs (`lint`, `typecheck`, `test-unit`, `test-integration`, `frontend`) — none of
them spin up a fresh database, run migrations against it in isolation, or compare the
resulting schema to the SQLAlchemy models in `core/`. `test-integration` does use a
Postgres service container, but it's there to support application-level integration
tests, not to validate the migration chain itself — a broken or drifted migration could
still slip through if the app happens to still start up against a partially-applied
schema.

**Root cause:** Missing CI job (and missing supporting script) for automated migration
validation. This isn't a bug to fix in application code — it's a gap in CI coverage.

**Confirmed while investigating:** `alembic/env.py` already imports `Base` from
`core/models.py` and sets `target_metadata = Base.metadata` (line ~26). This means
Alembic's autogenerate/comparison machinery already has access to the live model
definitions — drift detection can be built on top of this directly, with no additional
wiring needed in `env.py` itself.

### Map
Files I expect to touch or create:
- `.github/workflows/ci.yml` — Add a new `migration-check` job, modeled closely on the
  existing `test-integration` job's Postgres service block (same image, health check
  pattern, env vars), but running only migrations + a schema check instead of pytest.
- `scripts/validate_migrations.sh` (new file) — Script that runs `alembic upgrade head`
  against a fresh DB and then checks for schema drift. This is the file named directly
  in the issue's "Relevant files" list.
- `alembic/env.py` — I'll need to read this closely to understand how the target
  metadata is wired up (it already has a comment referencing "autogenerate" support),
  since schema-drift detection needs access to the same `Base.metadata` the models use.
- `core/models.py` — Where `Base` is declared. Confirmed via `alembic/env.py` (which
  imports `Base` from here and sets `target_metadata = Base.metadata`). The validation
  script will need to import this same `Base` to compare live schema against models.
- `core/database.py` — Where I saw `init_db()` and the SQLAlchemy engine/session setup
  during earlier debugging; relevant for confirming how the app itself connects, though
  not where `Base` is defined.
- `alembic/versions/001_initial_schema.py` and `002_add_error_message_to_reviews.py` —
  Not modifying these, but I'll reference them to confirm the validation script handles
  a multi-migration chain, not just a single migration.

### Plan
1. ~~Read `alembic/env.py` to confirm model metadata wiring~~ — Done: confirmed
   `target_metadata = Base.metadata` (imported from `core/models.py`) is already set up
   correctly, so drift detection has what it needs without further changes to `env.py`.
2. Write `scripts/validate_migrations.sh`: starts a throwaway Postgres container (or
   reuses the CI service container), runs `alembic upgrade head`, then runs
   `alembic check` (or `alembic revision --autogenerate --check` if using an older
   Alembic version that lacks `check`) to detect if the models have drifted from the
   latest migration.
3. Test the script locally first against my already-running `docker compose` Postgres
   instance before wiring it into CI, so I'm not debugging CI and the script logic at
   the same time.
4. Add the `migration-check` job to `.github/workflows/ci.yml`, copying the Postgres
   service block from `test-integration` (same health-check config) and calling
   `scripts/validate_migrations.sh` as the run step.
5. Open a PR and confirm the new job runs and passes against the current clean
   migration state (a true positive — job should pass since migrations are currently fine).
6. As a manual check, temporarily add a throwaway model field with no matching migration
   and confirm the job fails as expected, then revert that change before finalizing.
7. Run `make lint` and `make typecheck` locally to make sure the new script/workflow
   changes don't break anything else in CI.

### Inputs & outputs
**New script:** `scripts/validate_migrations.sh`
- Input: a running (fresh) Postgres instance reachable via `DATABASE_URL`
- Behavior: runs `alembic upgrade head`, then compares live schema against
  `Base.metadata` from `core/database.py` (or wherever `Base` lives)
- Output: exit code 0 if migrations applied cleanly and schema matches models; non-zero
  exit code with a clear error message if either step fails

**CI job:** `migration-check` in `.github/workflows/ci.yml`
- Input: PR/push trigger, fresh Postgres service container
- Output: pass/fail status check on the PR, visible alongside the other CI jobs

### Risks & unknowns
1. **Alembic version compatibility for drift detection.** I don't yet know if the
   installed Alembic version (I saw `alembic>=1.13.0` in `pyproject.toml`, but the
   actual resolved version during `make setup` was `1.18.5`) supports the newer
   `alembic check` command cleanly, or if I need the older
   `alembic revision --autogenerate --check` workaround. I'll confirm by running both
   locally before committing to one approach in the script.
2. **CI Postgres port assumption.** The existing `test-integration` job hardcodes
   `localhost:5432` for its service container, but my local `docker-compose.yml` maps
   Postgres to `5433` on the host. This shouldn't be a problem in CI itself, since GitHub
   Actions service containers aren't affected by my local port remap — but I want to
   double check I'm not carrying over any local-only assumptions into the workflow file.
3. **False positives from Chroma or Redis state.** Since `docker compose` also spins up
   `vector-db` (Chroma) and Redis, I need to confirm the validation script only depends
   on Postgres and doesn't accidentally require the other services to be up, which would
   make the CI job flakier than necessary.
4. **Module name collision with the project's own alembic/ directory.** Discovered
   during implementation: importing `alembic.autogenerate` at module load time in
   `scripts/validate_migrations.py` caused `ModuleNotFoundError: No module named
   'alembic.autogenerate'` under pytest — the project's own migrations folder
   (also named `alembic/`) was being resolved instead of the installed pip package.
   Fixed by moving alembic/sqlalchemy/core imports to be local to the functions that
   need them, so pure functions can be imported and unit tested without triggering
   the collision.

5. **Redundant UniqueConstraint on users.email (real drift, not a false positive).**
   Running the drift checker against a fresh migrated database found that
   migration 001 creates both an explicit UniqueConstraint and a separate unique
   index on users.email, while the model only expects a unique index. Added
   migration 003 to drop the redundant constraint, bringing the schema back in
   line with core/models/user.py. Uniqueness enforcement on email is unaffected
   (the unique index remains).

6. **Alembic migration files require `# type: ignore[attr-defined]` on the `from
   alembic import op` import.** Discovered when the pre-commit mypy hook flagged
   `Module "alembic" has no attribute "op"` on the new migration — existing
   migrations (001, 002) already carry this same suppression comment as an
   established project convention, since `op` is a dynamically-created proxy mypy
   can't resolve. Matched the existing pattern.

### Edge cases
- **A migration that fails midway through (partial apply):** the script should exit
  non-zero and clearly indicate which migration failed, not silently continue.
- **A model change with no corresponding migration (drift, but `alembic upgrade head`
  itself still "succeeds"):** this is the main case from the issue — the check step
  needs to independently catch this even when upgrade exits 0.
- **Running against a Postgres instance that already has data/tables from a previous
  run (not a truly fresh DB):** the script should either fail clearly or explicitly
  drop/recreate the schema first, so a "dirty" leftover state doesn't produce a false pass.
- **No migrations exist yet in a hypothetical fresh fork (edge case for other
  contributors, not this repo currently):** script shouldn't error out ungracefully if
  `alembic/versions/` is empty — though this isn't a real scenario here since we already
  have two migrations.
