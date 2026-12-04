"""Store request receipt channel and requester contact details.

Revision ID: 0008_request_intake_details
Revises: 0007_refresh_sessions
"""
from alembic import op
import sqlalchemy as sa


revision = "0008_request_intake_details"
down_revision = "0007_refresh_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("cases", sa.Column("received_channel", sa.String(length=40), nullable=True))
    op.add_column("cases", sa.Column("requesting_officer_position", sa.String(length=160), nullable=True))
    op.add_column("cases", sa.Column("requesting_officer_email", sa.String(length=320), nullable=True))
    op.add_column("cases", sa.Column("requesting_officer_telephone", sa.String(length=50), nullable=True))
    op.add_column("cases", sa.Column("contact_person_position", sa.String(length=160), nullable=True))


def downgrade() -> None:
    op.drop_column("cases", "contact_person_position")
    op.drop_column("cases", "requesting_officer_telephone")
    op.drop_column("cases", "requesting_officer_email")
    op.drop_column("cases", "requesting_officer_position")
    op.drop_column("cases", "received_channel")
