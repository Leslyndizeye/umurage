"""Persist the current case registration wizard step.

Revision ID: 0005_case_registration_step
Revises: 0004_affected_party_identifiers
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_case_registration_step"
down_revision = "0004_affected_party_identifiers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("cases", sa.Column("registration_step", sa.Integer(), server_default="0", nullable=False))
    op.alter_column("cases", "registration_step", server_default=None)


def downgrade() -> None:
    op.drop_column("cases", "registration_step")
