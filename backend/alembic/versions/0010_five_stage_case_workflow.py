"""Add sequential opinion review and signature history.

Revision ID: 0010_five_stage_case_workflow
Revises: 0009_case_assignment_activity
"""
from alembic import op
import sqlalchemy as sa


revision = "0010_five_stage_case_workflow"
down_revision = "0009_case_assignment_activity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("cases", sa.Column("workflow_stage", sa.String(length=32), nullable=True))
    op.create_index("ix_cases_workflow_stage", "cases", ["workflow_stage"])
    op.execute("UPDATE cases SET workflow_stage = 'ASSIGNED_STAFF' WHERE status = 'ASSIGNED' AND assigned_officer_id IS NOT NULL")

    op.create_table(
        "legal_opinion_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_by_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("case_id", "version_number", name="uq_legal_opinion_case_version"),
    )
    op.create_index("ix_legal_opinion_versions_case_id", "legal_opinion_versions", ["case_id"])

    op.create_table(
        "case_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("stage", sa.String(length=32), nullable=False),
        sa.Column("action", sa.String(length=24), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("opinion_version_id", sa.Uuid(), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["opinion_version_id"], ["legal_opinion_versions.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_case_reviews_case_created", "case_reviews", ["case_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_case_reviews_case_created", table_name="case_reviews")
    op.drop_table("case_reviews")
    op.drop_index("ix_legal_opinion_versions_case_id", table_name="legal_opinion_versions")
    op.drop_table("legal_opinion_versions")
    op.drop_index("ix_cases_workflow_stage", table_name="cases")
    op.drop_column("cases", "workflow_stage")
