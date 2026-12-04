"""Record case assignment events in the case activity history.

Revision ID: 0009_case_assignment_activity
Revises: 0008_request_intake_details
"""
from alembic import op
import sqlalchemy as sa


revision = "0009_case_assignment_activity"
down_revision = "0008_request_intake_details"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "case_activities",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_case_activities_case_created", "case_activities", ["case_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_case_activities_case_created", table_name="case_activities")
    op.drop_table("case_activities")
