"""Add a separate reviewed description to each Legal Library article.

Revision ID: 0018_legal_article_descriptions
Revises: 0017_historical_cases_and_reusable_signatures
"""
from alembic import op
import sqlalchemy as sa


revision = "0018_legal_article_descriptions"
down_revision = "0017_historical_signatures"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "legal_library_articles",
        sa.Column("detailed_description", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("legal_library_articles", "detailed_description")
