"""Add typed identifiers and multiple roles for affected parties.

Revision ID: 0004_affected_party_identifiers
Revises: 0003_case_reference_catalogues
"""
from alembic import op
import sqlalchemy as sa


revision = "0004_affected_party_identifiers"
down_revision = "0003_case_reference_catalogues"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "case_parties",
        sa.Column("roles", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
    )
    op.add_column("case_parties", sa.Column("identifier_type", sa.String(length=48), nullable=True))
    op.execute("UPDATE case_parties SET roles = json_build_array(role)")
    op.alter_column("case_parties", "roles", server_default=None)


def downgrade() -> None:
    op.drop_column("case_parties", "identifier_type")
    op.drop_column("case_parties", "roles")
