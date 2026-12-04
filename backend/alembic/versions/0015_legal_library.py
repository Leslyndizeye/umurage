"""Add central legal library, article records and case source references.

Revision ID: 0015_legal_library
Revises: 0014_case_document_extraction
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0015_legal_library"
down_revision = "0014_case_document_extraction"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "legal_library_documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("instrument_number", sa.String(length=160), nullable=True),
        sa.Column("year", sa.Integer(), nullable=True),
        sa.Column("document_type", sa.String(length=32), nullable=False, server_default="OTHER"),
        sa.Column("enacted_date", sa.Date(), nullable=True),
        sa.Column("publication_date", sa.Date(), nullable=True),
        sa.Column("effective_date", sa.Date(), nullable=True),
        sa.Column("gazette_reference", sa.String(length=240), nullable=True),
        sa.Column("issuing_authority", sa.String(length=240), nullable=True),
        sa.Column("language", sa.String(length=32), nullable=True),
        sa.Column("legal_domain", sa.String(length=160), nullable=True),
        sa.Column("legal_status", sa.String(length=32), nullable=False, server_default="UNKNOWN"),
        sa.Column("source_url", sa.String(length=2048), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=80), nullable=False),
        sa.Column("content_type", sa.String(length=120), nullable=False, server_default="application/pdf"),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("extraction_status", sa.String(length=16), nullable=False, server_default="PENDING"),
        sa.Column("extraction_method", sa.String(length=24), nullable=True),
        sa.Column("extraction_error", sa.String(length=240), nullable=True),
        sa.Column("extraction_attempted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("import_status", sa.String(length=24), nullable=False, server_default="PENDING_REVIEW"),
        sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("previous_version_id", sa.Uuid(), nullable=True),
        sa.Column("created_by_id", sa.Uuid(), nullable=False),
        sa.Column("updated_by_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["previous_version_id"], ["legal_library_documents.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_key"),
    )
    op.create_index("ix_legal_library_documents_sha256", "legal_library_documents", ["sha256"])
    op.create_table(
        "legal_library_articles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("article_number", sa.String(length=80), nullable=False),
        sa.Column("heading", sa.String(length=500), nullable=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("chapter_or_section", sa.String(length=240), nullable=True),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("language", sa.String(length=32), nullable=True),
        sa.Column("verification_status", sa.String(length=24), nullable=False, server_default="NEEDS_REVIEW"),
        sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_by_id", sa.Uuid(), nullable=False),
        sa.Column("updated_by_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["legal_library_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_legal_library_articles_document_id", "legal_library_articles", ["document_id"])
    op.create_table(
        "legal_library_imports",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("import_type", sa.String(length=12), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="COMPLETED"),
        sa.Column("summary", sa.JSON(), nullable=False),
        sa.Column("created_by_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "legal_library_import_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("import_id", sa.Uuid(), nullable=False),
        sa.Column("filename", sa.String(length=500), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("message", sa.String(length=500), nullable=True),
        sa.Column("document_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["import_id"], ["legal_library_imports.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["document_id"], ["legal_library_documents.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_legal_library_import_items_import_id", "legal_library_import_items", ["import_id"])
    op.create_table(
        "legal_library_relations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source_document_id", sa.Uuid(), nullable=False),
        sa.Column("target_document_id", sa.Uuid(), nullable=False),
        sa.Column("relation_type", sa.String(length=24), nullable=False),
        sa.Column("created_by_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["source_document_id"], ["legal_library_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_document_id"], ["legal_library_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_legal_library_relations_source_document_id", "legal_library_relations", ["source_document_id"])
    op.create_index("ix_legal_library_relations_target_document_id", "legal_library_relations", ["target_document_id"])
    op.create_table(
        "legal_library_audit_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(length=48), nullable=False),
        sa.Column("record_type", sa.String(length=24), nullable=False),
        sa.Column("record_id", sa.Uuid(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_legal_library_audit_events_record_id", "legal_library_audit_events", ["record_id"])
    op.add_column("case_legal_sources", sa.Column("library_document_id", sa.Uuid(), nullable=True))
    op.add_column("case_legal_sources", sa.Column("library_article_id", sa.Uuid(), nullable=True))
    op.create_foreign_key("fk_case_legal_sources_library_document", "case_legal_sources", "legal_library_documents", ["library_document_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_case_legal_sources_library_article", "case_legal_sources", "legal_library_articles", ["library_article_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_case_legal_sources_library_document_id", "case_legal_sources", ["library_document_id"])
    op.create_index("ix_case_legal_sources_library_article_id", "case_legal_sources", ["library_article_id"])


def downgrade() -> None:
    op.drop_index("ix_case_legal_sources_library_article_id", table_name="case_legal_sources")
    op.drop_index("ix_case_legal_sources_library_document_id", table_name="case_legal_sources")
    op.drop_constraint("fk_case_legal_sources_library_article", "case_legal_sources", type_="foreignkey")
    op.drop_constraint("fk_case_legal_sources_library_document", "case_legal_sources", type_="foreignkey")
    op.drop_column("case_legal_sources", "library_article_id")
    op.drop_column("case_legal_sources", "library_document_id")
    op.drop_index("ix_legal_library_audit_events_record_id", table_name="legal_library_audit_events")
    op.drop_table("legal_library_audit_events")
    op.drop_index("ix_legal_library_relations_target_document_id", table_name="legal_library_relations")
    op.drop_index("ix_legal_library_relations_source_document_id", table_name="legal_library_relations")
    op.drop_table("legal_library_relations")
    op.drop_index("ix_legal_library_import_items_import_id", table_name="legal_library_import_items")
    op.drop_table("legal_library_import_items")
    op.drop_table("legal_library_imports")
    op.drop_index("ix_legal_library_articles_document_id", table_name="legal_library_articles")
    op.drop_table("legal_library_articles")
    op.drop_index("ix_legal_library_documents_sha256", table_name="legal_library_documents")
    op.drop_table("legal_library_documents")
