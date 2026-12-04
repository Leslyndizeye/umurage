"""Add provisional organizational, legal-work, tax and case detail catalogues.

Revision ID: 0003_case_reference_catalogues
Revises: 0002_phase2_cases

The migration only adds schema. Initial public-reference rows are installed by
the idempotent legal_catalogue seed command after deployment review.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003_case_reference_catalogues"
down_revision: Union[str, Sequence[str], None] = "0002_phase2_cases"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("departments", sa.Column("parent_id", sa.Uuid(), nullable=True))
    op.add_column("departments", sa.Column("unit_type", sa.String(32), server_default="DEPARTMENT", nullable=False))
    op.add_column("departments", sa.Column("verification_status", sa.String(32), server_default="AWAITING_CONFIRMATION", nullable=False))
    op.create_foreign_key("fk_departments_parent_id", "departments", "departments", ["parent_id"], ["id"], ondelete="RESTRICT")
    op.create_index("ix_departments_parent_id", "departments", ["parent_id"])

    columns = [
        ("requesting_party_name", sa.String(240)), ("division_id", sa.Uuid()),
        ("legal_work_category_code", sa.String(80)), ("request_type_code", sa.String(100)),
        ("other_request_explanation", sa.Text()), ("background_facts", sa.Text()),
        ("additional_legal_questions", sa.JSON(), "[]"), ("requested_assistance", sa.Text()),
        ("expected_deliverable", sa.String(200)), ("previous_actions", sa.Text()),
        ("incoming_reference", sa.String(120)), ("tax_related", sa.Boolean(), "false"),
        ("tax_regime_code", sa.String(80)), ("tax_type_codes", sa.JSON(), "[]"), ("tax_periods", sa.JSON(), "[]"),
        ("transaction_reference", sa.String(160)), ("disputed_principal", sa.Numeric(18, 2)),
        ("disputed_penalties", sa.Numeric(18, 2)), ("disputed_interest", sa.Numeric(18, 2)),
        ("priority", sa.String(16), "ROUTINE"), ("priority_reason", sa.Text()),
        ("statutory_deadline", sa.Date()), ("deadline_basis", sa.Text()),
        ("triggering_event_date", sa.Date()), ("deadline_verified_by", sa.String(200)),
        ("hearing_date", sa.Date()), ("internal_target_date", sa.Date()),
        ("confidentiality", sa.String(32), "INTERNAL"), ("privilege_reviewed", sa.Boolean(), "false"),
        ("legal_privileged", sa.Boolean(), "false"), ("continuation_of_case_id", sa.Uuid()),
        ("other_related_case_references", sa.JSON(), "[]"),
        ("court_name", sa.String(200)), ("court_case_reference", sa.String(120)), ("litigation_stage", sa.String(80)),
        ("contract_counterparty", sa.String(240)), ("contract_value", sa.Numeric(18, 2)), ("contract_version", sa.String(80)),
        ("draft_instrument_name", sa.String(240)), ("draft_instrument_version", sa.String(80)),
        ("proposed_change_purpose", sa.Text()), ("proposed_effective_date", sa.Date()),
        ("tax_decision_date", sa.Date()), ("objection_received_date", sa.Date()),
    ]
    for item in columns:
        name, column_type, *default = item
        kwargs = {"nullable": not bool(default)}
        if default:
            # PostgreSQL requires JSON defaults to be SQL string literals;
            # emitting DEFAULT [] is invalid syntax. The column type provides
            # the JSON context for this literal.
            if default[0] == "[]":
                kwargs["server_default"] = sa.text("'[]'")
            elif default[0] == "false":
                kwargs["server_default"] = sa.text("false")
            else:
                kwargs["server_default"] = default[0]
        op.add_column("cases", sa.Column(name, column_type, **kwargs))
    op.create_foreign_key("fk_cases_division_id", "cases", "departments", ["division_id"], ["id"])
    op.create_foreign_key("fk_cases_continuation_case", "cases", "cases", ["continuation_of_case_id"], ["id"], ondelete="SET NULL")
    op.add_column("case_legal_sources", sa.Column("reference_type", sa.String(24), nullable=False, server_default="LEGISLATION"))
    op.add_column("case_legal_sources", sa.Column("verified_by_id", sa.Uuid(), nullable=True))
    op.add_column("case_legal_sources", sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True))
    op.create_foreign_key("fk_case_legal_sources_verified_by", "case_legal_sources", "users", ["verified_by_id"], ["id"])

    op.create_table(
        "legal_work_categories",
        sa.Column("code", sa.String(80), primary_key=True), sa.Column("name", sa.String(160), nullable=False, unique=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_other", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("verification_status", sa.String(32), nullable=False, server_default="PROPOSED_TAXONOMY"),
    )
    op.create_table(
        "legal_request_types",
        sa.Column("code", sa.String(100), primary_key=True), sa.Column("category_code", sa.String(80), nullable=False),
        sa.Column("name", sa.String(180), nullable=False), sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_other", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.ForeignKeyConstraint(["category_code"], ["legal_work_categories.code"], ondelete="CASCADE"),
        sa.UniqueConstraint("category_code", "name"),
    )
    op.create_index("ix_legal_request_types_category_code", "legal_request_types", ["category_code"])
    op.create_table(
        "tax_regimes", sa.Column("code", sa.String(80), primary_key=True), sa.Column("name", sa.String(160), nullable=False, unique=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "tax_types", sa.Column("code", sa.String(100), primary_key=True), sa.Column("regime_code", sa.String(80), nullable=False),
        sa.Column("name", sa.String(180), nullable=False), sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.ForeignKeyConstraint(["regime_code"], ["tax_regimes.code"], ondelete="CASCADE"),
        sa.UniqueConstraint("regime_code", "name"),
    )
    op.create_index("ix_tax_types_regime_code", "tax_types", ["regime_code"])
    op.create_table(
        "case_parties", sa.Column("id", sa.Uuid(), nullable=False), sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(32), nullable=False), sa.Column("name", sa.String(240), nullable=False),
        sa.Column("party_type", sa.String(24), nullable=False, server_default="ORGANISATION"),
        sa.Column("contact_email", sa.String(320)), sa.Column("contact_telephone", sa.String(50)), sa.Column("identifier", sa.String(120)),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"), sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_case_parties_case_id", "case_parties", ["case_id"])
    op.create_table(
        "case_correspondence", sa.Column("id", sa.Uuid(), nullable=False), sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("correspondence_date", sa.Date(), nullable=False), sa.Column("direction", sa.String(12), nullable=False),
        sa.Column("sender", sa.String(240), nullable=False), sa.Column("recipient", sa.String(240), nullable=False),
        sa.Column("channel", sa.String(32), nullable=False), sa.Column("reference_number", sa.String(120)),
        sa.Column("subject", sa.String(240), nullable=False), sa.Column("document_id", sa.Uuid()),
        sa.Column("responsible_staff_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["document_id"], ["case_attachments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["responsible_staff_id"], ["users.id"]), sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_case_correspondence_case_id", "case_correspondence", ["case_id"])
    op.add_column("case_attachments", sa.Column("document_category", sa.String(40), nullable=False, server_default="OTHER"))
    op.add_column("case_attachments", sa.Column("document_date", sa.Date(), nullable=True))
    op.add_column("case_attachments", sa.Column("source_party", sa.String(240), nullable=True))
    op.add_column("case_attachments", sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"))


def downgrade() -> None:
    op.drop_constraint("fk_case_legal_sources_verified_by", "case_legal_sources", type_="foreignkey")
    for name in ("verified_at", "verified_by_id", "reference_type"):
        op.drop_column("case_legal_sources", name)
    op.drop_index("ix_case_correspondence_case_id", table_name="case_correspondence")
    op.drop_table("case_correspondence")
    for name in ("document_category", "document_date", "source_party", "version_number"):
        op.drop_column("case_attachments", name)
    op.drop_index("ix_case_parties_case_id", table_name="case_parties")
    op.drop_table("case_parties")
    op.drop_index("ix_tax_types_regime_code", table_name="tax_types")
    op.drop_table("tax_types")
    op.drop_table("tax_regimes")
    op.drop_index("ix_legal_request_types_category_code", table_name="legal_request_types")
    op.drop_table("legal_request_types")
    op.drop_table("legal_work_categories")
    op.drop_constraint("fk_cases_continuation_case", "cases", type_="foreignkey")
    op.drop_constraint("fk_cases_division_id", "cases", type_="foreignkey")
    for item in reversed([
        "requesting_party_name", "division_id", "legal_work_category_code", "request_type_code", "other_request_explanation", "background_facts",
        "additional_legal_questions", "requested_assistance", "expected_deliverable", "previous_actions", "incoming_reference", "tax_related",
        "tax_regime_code", "tax_type_codes", "tax_periods", "transaction_reference", "disputed_principal", "disputed_penalties", "disputed_interest", "priority",
        "priority_reason", "statutory_deadline", "deadline_basis", "triggering_event_date", "deadline_verified_by", "hearing_date", "internal_target_date",
        "confidentiality", "privilege_reviewed", "legal_privileged", "continuation_of_case_id", "other_related_case_references",
        "court_name", "court_case_reference", "litigation_stage", "contract_counterparty", "contract_value", "contract_version",
        "draft_instrument_name", "draft_instrument_version", "proposed_change_purpose", "proposed_effective_date", "tax_decision_date", "objection_received_date",
    ]):
        op.drop_column("cases", item)
    op.drop_index("ix_departments_parent_id", table_name="departments")
    op.drop_constraint("fk_departments_parent_id", "departments", type_="foreignkey")
    for name in ("verification_status", "unit_type", "parent_id"):
        op.drop_column("departments", name)
