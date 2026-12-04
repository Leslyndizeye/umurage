"""Persist links to external supporting case materials.

Revision ID: 0013_case_document_links
Revises: 0012_related_case_search
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0013_case_document_links"
down_revision = "0012_related_case_search"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "case_document_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("url", sa.String(length=2048), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("added_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["added_by_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_case_document_links_case_id", "case_document_links", ["case_id"])


def downgrade() -> None:
    op.drop_index("ix_case_document_links_case_id", table_name="case_document_links")
    op.drop_table("case_document_links")
