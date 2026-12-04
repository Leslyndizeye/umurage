"""Persist authorised related-case links and index legal case text.

Revision ID: 0012_related_case_search
Revises: 0011_admin_user_lifecycle
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0012_related_case_search"
down_revision = "0011_admin_user_lifecycle"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "case_related_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("related_case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("added_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("case_id <> related_case_id", name="ck_case_related_not_self"),
        sa.ForeignKeyConstraint(["added_by_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["related_case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("case_id", "related_case_id", name="uq_case_related_pair"),
    )
    op.create_index("ix_case_related_links_case_id", "case_related_links", ["case_id"])
    op.create_index("ix_case_related_links_related_case_id", "case_related_links", ["related_case_id"])
    op.execute(
        "CREATE INDEX ix_cases_related_fts ON cases USING GIN (to_tsvector('simple', "
        "coalesce(title, '') || ' ' || coalesce(description, '') || ' ' || "
        "coalesce(background_facts, '') || ' ' || coalesce(legal_question, '') || ' ' || "
        "coalesce(previous_actions, '') || ' ' || coalesce(tax_context, '') || ' ' || "
        "coalesce(tax_topic, '')))"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_cases_related_fts")
    op.drop_index("ix_case_related_links_related_case_id", table_name="case_related_links")
    op.drop_index("ix_case_related_links_case_id", table_name="case_related_links")
    op.drop_table("case_related_links")
