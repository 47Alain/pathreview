"""Remove redundant unique constraint on users.email

Revision ID: 003
Revises: 002
Create Date: 2026-07-27

"""

from alembic import op  # type: ignore[attr-defined]

# revision identifiers, used by Alembic.
revision = "003"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Drop the redundant explicit unique constraint on users.email.

    The User model (core/models/user.py) declares `unique=True, index=True` on the
    email column, which SQLAlchemy represents as a single unique index
    (ix_users_email) rather than a separate table-level UniqueConstraint. The
    initial migration (001) created both a unique index AND an explicit
    UniqueConstraint (uq_users_email) — redundant, since the unique index alone
    already enforces uniqueness. This left the live schema drifted from what
    Base.metadata expects, caught by the new migration-check CI job (see
    scripts/validate_migrations.py, issue #129). Dropping the constraint here
    brings the schema back in line with the models; the unique index is untouched,
    so uniqueness enforcement on email is unaffected.
    """
    op.drop_constraint("uq_users_email", "users", type_="unique")


def downgrade() -> None:
    """Recreate the redundant unique constraint (for downgrade symmetry only)."""
    op.create_unique_constraint("uq_users_email", "users", ["email"])
