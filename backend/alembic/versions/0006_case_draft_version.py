"""Add optimistic concurrency version to case records.

Revision ID: 0006_case_draft_version
Revises: 0005_case_registration_step
"""
from alembic import op
import sqlalchemy as sa

revision = "0006_case_draft_version"
down_revision = "0005_case_registration_step"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("cases", sa.Column("version", sa.Integer(), server_default="1", nullable=False))
    op.alter_column("cases", "version", server_default=None)


def downgrade() -> None:
    op.drop_column("cases", "version")
