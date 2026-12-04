"""Track safe searchable text extraction for case documents.

Revision ID: 0014_case_document_extraction
Revises: 0013_case_document_links
"""
from alembic import op
import sqlalchemy as sa


revision = "0014_case_document_extraction"
down_revision = "0013_case_document_links"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("case_attachments", sa.Column("extraction_status", sa.String(length=16), server_default="PENDING", nullable=False))
    op.add_column("case_attachments", sa.Column("extracted_text", sa.Text(), nullable=True))
    op.add_column("case_attachments", sa.Column("extraction_method", sa.String(length=24), nullable=True))
    op.add_column("case_attachments", sa.Column("extraction_error", sa.String(length=240), nullable=True))
    op.add_column("case_attachments", sa.Column("extraction_attempted_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint("ck_case_attachments_extraction_status", "case_attachments", "extraction_status IN ('PENDING', 'COMPLETED', 'FAILED')")
    op.execute(
        "CREATE INDEX ix_case_attachments_extracted_fts ON case_attachments USING GIN "
        "(to_tsvector('simple', coalesce(extracted_text, '')))"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_case_attachments_extracted_fts")
    op.drop_constraint("ck_case_attachments_extraction_status", "case_attachments", type_="check")
    op.drop_column("case_attachments", "extraction_attempted_at")
    op.drop_column("case_attachments", "extraction_error")
    op.drop_column("case_attachments", "extraction_method")
    op.drop_column("case_attachments", "extracted_text")
    op.drop_column("case_attachments", "extraction_status")
