"""Add Phase 2 case registration records.

Revision ID: 0002_phase2_cases
Revises: 0001_phase1
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_phase2_cases"
down_revision: Union[str, Sequence[str], None] = "0001_phase1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "cases",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("reference", sa.String(40), nullable=True),
        sa.Column("source", sa.String(24), nullable=False),
        sa.Column("submitter_type", sa.String(24)), sa.Column("submitter_name", sa.String(240)),
        sa.Column("contact_person", sa.String(200)), sa.Column("email", sa.String(320)),
        sa.Column("telephone", sa.String(50)), sa.Column("address", sa.Text()),
        sa.Column("identification_reference", sa.String(120)),
        sa.Column("requesting_department_id", sa.Uuid(), nullable=True),
        sa.Column("requesting_officer", sa.String(200)), sa.Column("officer_contact", sa.String(320)),
        sa.Column("internal_reference", sa.String(120)), sa.Column("request_type", sa.String(100), nullable=False),
        sa.Column("title", sa.String(240), nullable=False), sa.Column("description", sa.Text(), nullable=False),
        sa.Column("legal_question", sa.Text(), nullable=False), sa.Column("received_date", sa.Date()),
        sa.Column("due_date", sa.Date()), sa.Column("tax_type", sa.String(120)), sa.Column("tax_topic", sa.String(160)),
        sa.Column("tax_period", sa.String(120)), sa.Column("financial_year", sa.String(20)),
        sa.Column("amount_in_dispute", sa.Numeric(18, 2)), sa.Column("currency", sa.String(3)),
        sa.Column("tax_context", sa.Text()), sa.Column("status", sa.String(24), nullable=False, server_default="DRAFT"),
        sa.Column("registrar_id", sa.Uuid(), nullable=False), sa.Column("assigned_officer_id", sa.Uuid()),
        sa.Column("supervisor_id", sa.Uuid()), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(["requesting_department_id"], ["departments.id"]),
        sa.ForeignKeyConstraint(["registrar_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["assigned_officer_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["supervisor_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("reference"),
    )
    op.create_index("ix_cases_reference", "cases", ["reference"], unique=True)
    op.create_index("ix_cases_status", "cases", ["status"])
    op.create_index("ix_cases_registrar_id", "cases", ["registrar_id"])
    op.create_index("ix_cases_assigned_officer_id", "cases", ["assigned_officer_id"])
    op.create_index("ix_cases_supervisor_id", "cases", ["supervisor_id"])
    op.create_index("ix_cases_status_created", "cases", ["status", "created_at"])
    op.create_table(
        "case_legal_sources", sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False), sa.Column("law_or_regulation", sa.String(240), nullable=False),
        sa.Column("article", sa.String(120)), sa.Column("description", sa.Text()), sa.Column("notes", sa.Text()),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"), sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_case_legal_sources_case_id", "case_legal_sources", ["case_id"])
    op.create_table(
        "case_attachments", sa.Column("id", sa.Uuid(), nullable=False), sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False), sa.Column("storage_key", sa.String(80), nullable=False),
        sa.Column("content_type", sa.String(120), nullable=False), sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("description", sa.Text()), sa.Column("uploaded_by_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by_id"], ["users.id"]), sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_key"),
    )
    op.create_index("ix_case_attachments_case_id", "case_attachments", ["case_id"])


def downgrade() -> None:
    op.drop_index("ix_case_attachments_case_id", table_name="case_attachments")
    op.drop_table("case_attachments")
    op.drop_index("ix_case_legal_sources_case_id", table_name="case_legal_sources")
    op.drop_table("case_legal_sources")
    for name in ("ix_cases_status_created", "ix_cases_supervisor_id", "ix_cases_assigned_officer_id", "ix_cases_registrar_id", "ix_cases_status", "ix_cases_reference"):
        op.drop_index(name, table_name="cases")
    op.drop_table("cases")
