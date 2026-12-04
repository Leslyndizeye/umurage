"""Preserve corpus metadata and distinguish manual case legal sources.

Revision ID: 0016_library_collection_sources
Revises: 0015_legal_library
"""
from alembic import op
import sqlalchemy as sa


revision = "0016_library_collection_sources"
down_revision = "0015_legal_library"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("legal_library_documents", sa.Column("source_website", sa.String(length=255), nullable=True))
    op.add_column("legal_library_documents", sa.Column("collection_category", sa.String(length=80), nullable=True))
    op.add_column("legal_library_documents", sa.Column("available_languages", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column("legal_library_documents", sa.Column("english_text", sa.Text(), nullable=True))
    op.add_column("legal_library_documents", sa.Column("english_text_status", sa.String(length=24), nullable=False, server_default="REVIEW_REQUIRED"))
    op.add_column("legal_library_import_items", sa.Column("source_url", sa.String(length=2048), nullable=True))
    op.add_column("legal_library_import_items", sa.Column("sha256", sa.String(length=64), nullable=True))
    op.add_column("legal_library_import_items", sa.Column("source_metadata", sa.JSON(), nullable=False, server_default="{}"))

    op.add_column("case_legal_sources", sa.Column("manually_added", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("case_legal_sources", sa.Column("exact_text", sa.Text(), nullable=True))
    op.add_column("case_legal_sources", sa.Column("summary", sa.Text(), nullable=True))
    op.add_column("case_legal_sources", sa.Column("source_url", sa.String(length=2048), nullable=True))
    op.add_column("case_legal_sources", sa.Column("language", sa.String(length=32), nullable=True))
    op.add_column("case_legal_sources", sa.Column("additional_notes", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("legal_library_import_items", "source_metadata")
    op.drop_column("legal_library_import_items", "sha256")
    op.drop_column("legal_library_import_items", "source_url")
    op.drop_column("case_legal_sources", "additional_notes")
    op.drop_column("case_legal_sources", "language")
    op.drop_column("case_legal_sources", "source_url")
    op.drop_column("case_legal_sources", "summary")
    op.drop_column("case_legal_sources", "exact_text")
    op.drop_column("case_legal_sources", "manually_added")
    op.drop_column("legal_library_documents", "english_text_status")
    op.drop_column("legal_library_documents", "english_text")
    op.drop_column("legal_library_documents", "available_languages")
    op.drop_column("legal_library_documents", "collection_category")
    op.drop_column("legal_library_documents", "source_website")
