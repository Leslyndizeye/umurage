"""Add clearly labelled historical case records and private reusable signatures.

Revision ID: 0017_historical_cases_and_reusable_signatures
Revises: 0016_library_collection_sources
"""
from alembic import op
import sqlalchemy as sa


revision = "0017_historical_signatures"
down_revision = "0016_library_collection_sources"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("cases", sa.Column("record_origin", sa.String(length=24), server_default="WORKFLOW", nullable=False))
    op.add_column("cases", sa.Column("historical_status", sa.String(length=32), nullable=True))
    op.add_column("cases", sa.Column("historical_source_key", sa.String(length=100), nullable=True))
    op.add_column("cases", sa.Column("historical_evidence", sa.JSON(), server_default="[]", nullable=False))
    op.add_column("cases", sa.Column("imported_by_id", sa.Uuid(), nullable=True))
    op.create_foreign_key("fk_cases_imported_by_id_users", "cases", "users", ["imported_by_id"], ["id"])
    op.create_unique_constraint("uq_cases_historical_source_key", "cases", ["historical_source_key"])

    op.create_table(
        "user_signatures",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("storage_key", sa.String(length=80), nullable=False),
        sa.Column("content_type", sa.String(length=32), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
        sa.UniqueConstraint("storage_key", name="uq_user_signatures_storage_key"),
    )

    op.add_column("case_reviews", sa.Column("signed_document_version", sa.Integer(), nullable=True))
    op.add_column("case_reviews", sa.Column("signed_document_hash", sa.String(length=64), nullable=True))
    op.add_column("case_reviews", sa.Column("signature_version", sa.Integer(), nullable=True))
    op.add_column("case_reviews", sa.Column("signature_snapshot_key", sa.String(length=80), nullable=True))


def downgrade() -> None:
    op.drop_column("case_reviews", "signature_snapshot_key")
    op.drop_column("case_reviews", "signature_version")
    op.drop_column("case_reviews", "signed_document_hash")
    op.drop_column("case_reviews", "signed_document_version")
    op.drop_table("user_signatures")
    op.drop_constraint("uq_cases_historical_source_key", "cases", type_="unique")
    op.drop_constraint("fk_cases_imported_by_id_users", "cases", type_="foreignkey")
    op.drop_column("cases", "imported_by_id")
    op.drop_column("cases", "historical_evidence")
    op.drop_column("cases", "historical_source_key")
    op.drop_column("cases", "historical_status")
    op.drop_column("cases", "record_origin")
