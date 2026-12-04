"""Store Legal Opinion sections separately for reliable validation.

Revision ID: 0020_structured_legal_opinions
Revises: 0019_users_legal_department
"""
from alembic import op
import sqlalchemy as sa


revision = "0020_structured_legal_opinions"
down_revision = "0019_users_legal_department"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "legal_opinion_versions",
        sa.Column("sections", sa.JSON(), server_default="{}", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("legal_opinion_versions", "sections")
