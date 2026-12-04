import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, JSON, Numeric, String, Text, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class CaseRecord(Base):
    __tablename__ = "cases"
    __table_args__ = (Index("ix_cases_status_created", "status", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    reference: Mapped[str | None] = mapped_column(String(40), unique=True, index=True)
    source: Mapped[str] = mapped_column(String(24), nullable=False)
    submitter_type: Mapped[str | None] = mapped_column(String(24))
    submitter_name: Mapped[str | None] = mapped_column(String(240))
    contact_person: Mapped[str | None] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(320))
    telephone: Mapped[str | None] = mapped_column(String(50))
    address: Mapped[str | None] = mapped_column(Text)
    identification_reference: Mapped[str | None] = mapped_column(String(120))
    requesting_department_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("departments.id"))
    requesting_officer: Mapped[str | None] = mapped_column(String(200))
    officer_contact: Mapped[str | None] = mapped_column(String(320))
    requesting_officer_position: Mapped[str | None] = mapped_column(String(160))
    requesting_officer_email: Mapped[str | None] = mapped_column(String(320))
    requesting_officer_telephone: Mapped[str | None] = mapped_column(String(50))
    contact_person_position: Mapped[str | None] = mapped_column(String(160))
    internal_reference: Mapped[str | None] = mapped_column(String(120))
    request_type: Mapped[str] = mapped_column(String(100), nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    legal_question: Mapped[str] = mapped_column(Text, nullable=False)
    received_date: Mapped[date | None] = mapped_column(Date)
    received_channel: Mapped[str | None] = mapped_column(String(40))
    due_date: Mapped[date | None] = mapped_column(Date)
    tax_type: Mapped[str | None] = mapped_column(String(120))
    tax_topic: Mapped[str | None] = mapped_column(String(160))
    tax_period: Mapped[str | None] = mapped_column(String(120))
    financial_year: Mapped[str | None] = mapped_column(String(20))
    amount_in_dispute: Mapped[float | None] = mapped_column(Numeric(18, 2))
    currency: Mapped[str | None] = mapped_column(String(3))
    tax_context: Mapped[str | None] = mapped_column(Text)
    requesting_party_name: Mapped[str | None] = mapped_column(String(240))
    division_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("departments.id"))
    legal_work_category_code: Mapped[str | None] = mapped_column(String(80))
    request_type_code: Mapped[str | None] = mapped_column(String(100))
    other_request_explanation: Mapped[str | None] = mapped_column(Text)
    background_facts: Mapped[str | None] = mapped_column(Text)
    additional_legal_questions: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    requested_assistance: Mapped[str | None] = mapped_column(Text)
    expected_deliverable: Mapped[str | None] = mapped_column(String(200))
    previous_actions: Mapped[str | None] = mapped_column(Text)
    incoming_reference: Mapped[str | None] = mapped_column(String(120))
    tax_related: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    tax_regime_code: Mapped[str | None] = mapped_column(String(80))
    tax_type_codes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    tax_periods: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    transaction_reference: Mapped[str | None] = mapped_column(String(160))
    disputed_principal: Mapped[float | None] = mapped_column(Numeric(18, 2))
    disputed_penalties: Mapped[float | None] = mapped_column(Numeric(18, 2))
    disputed_interest: Mapped[float | None] = mapped_column(Numeric(18, 2))
    priority: Mapped[str] = mapped_column(String(16), default="ROUTINE", nullable=False)
    priority_reason: Mapped[str | None] = mapped_column(Text)
    statutory_deadline: Mapped[date | None] = mapped_column(Date)
    deadline_basis: Mapped[str | None] = mapped_column(Text)
    triggering_event_date: Mapped[date | None] = mapped_column(Date)
    deadline_verified_by: Mapped[str | None] = mapped_column(String(200))
    hearing_date: Mapped[date | None] = mapped_column(Date)
    internal_target_date: Mapped[date | None] = mapped_column(Date)
    confidentiality: Mapped[str] = mapped_column(String(32), default="INTERNAL", nullable=False)
    privilege_reviewed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    legal_privileged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    continuation_of_case_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cases.id"))
    other_related_case_references: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    court_name: Mapped[str | None] = mapped_column(String(200))
    court_case_reference: Mapped[str | None] = mapped_column(String(120))
    litigation_stage: Mapped[str | None] = mapped_column(String(80))
    contract_counterparty: Mapped[str | None] = mapped_column(String(240))
    contract_value: Mapped[float | None] = mapped_column(Numeric(18, 2))
    contract_version: Mapped[str | None] = mapped_column(String(80))
    draft_instrument_name: Mapped[str | None] = mapped_column(String(240))
    draft_instrument_version: Mapped[str | None] = mapped_column(String(80))
    proposed_change_purpose: Mapped[str | None] = mapped_column(Text)
    proposed_effective_date: Mapped[date | None] = mapped_column(Date)
    tax_decision_date: Mapped[date | None] = mapped_column(Date)
    objection_received_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="DRAFT", index=True)
    workflow_stage: Mapped[str | None] = mapped_column(String(32), index=True)
    record_origin: Mapped[str] = mapped_column(String(24), nullable=False, default="WORKFLOW", server_default="WORKFLOW")
    historical_status: Mapped[str | None] = mapped_column(String(32))
    historical_source_key: Mapped[str | None] = mapped_column(String(100), unique=True)
    historical_evidence: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False, server_default="[]")
    imported_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    registration_step: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    registrar_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    assigned_officer_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    supervisor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    legal_sources: Mapped[list["CaseLegalSource"]] = relationship(back_populates="case", cascade="all, delete-orphan", lazy="selectin")
    attachments: Mapped[list["CaseAttachment"]] = relationship(back_populates="case", cascade="all, delete-orphan", lazy="selectin")
    document_links: Mapped[list["CaseDocumentLink"]] = relationship(back_populates="case", cascade="all, delete-orphan", lazy="selectin", order_by="CaseDocumentLink.created_at")
    affected_parties: Mapped[list["CaseParty"]] = relationship(back_populates="case", cascade="all, delete-orphan", lazy="selectin")
    correspondence: Mapped[list["CaseCorrespondence"]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    activities: Mapped[list["CaseActivity"]] = relationship(back_populates="case", cascade="all, delete-orphan", lazy="selectin", order_by="CaseActivity.created_at")
    opinion_versions: Mapped[list["LegalOpinionVersion"]] = relationship(back_populates="case", cascade="all, delete-orphan", lazy="selectin", order_by="LegalOpinionVersion.version_number")
    reviews: Mapped[list["CaseReview"]] = relationship(back_populates="case", cascade="all, delete-orphan", lazy="selectin", order_by="CaseReview.created_at")
    related_case_links: Mapped[list["CaseRelatedLink"]] = relationship(foreign_keys="CaseRelatedLink.case_id", cascade="all, delete-orphan", lazy="selectin", order_by="CaseRelatedLink.created_at")
    department: Mapped["Department | None"] = relationship(foreign_keys="CaseRecord.requesting_department_id")
    division: Mapped["Department | None"] = relationship(foreign_keys="CaseRecord.division_id")

    __mapper_args__ = {"version_id_col": version}


class CaseParty(Base):
    __tablename__ = "case_parties"
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    roles: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    name: Mapped[str] = mapped_column(String(240), nullable=False)
    party_type: Mapped[str] = mapped_column(String(24), nullable=False, default="ORGANISATION")
    contact_email: Mapped[str | None] = mapped_column(String(320))
    contact_telephone: Mapped[str | None] = mapped_column(String(50))
    identifier: Mapped[str | None] = mapped_column(String(120))
    identifier_type: Mapped[str | None] = mapped_column(String(48))
    case: Mapped[CaseRecord] = relationship(back_populates="affected_parties")


class CaseCorrespondence(Base):
    __tablename__ = "case_correspondence"
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    correspondence_date: Mapped[date] = mapped_column(Date, nullable=False)
    direction: Mapped[str] = mapped_column(String(12), nullable=False)
    sender: Mapped[str] = mapped_column(String(240), nullable=False)
    recipient: Mapped[str] = mapped_column(String(240), nullable=False)
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    reference_number: Mapped[str | None] = mapped_column(String(120))
    subject: Mapped[str] = mapped_column(String(240), nullable=False)
    document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("case_attachments.id", ondelete="SET NULL"))
    responsible_staff_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)


class CaseActivity(Base):
    __tablename__ = "case_activities"
    __table_args__ = (Index("ix_case_activities_case_created", "case_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    case: Mapped[CaseRecord] = relationship(back_populates="activities")


class LegalOpinionVersion(Base):
    __tablename__ = "legal_opinion_versions"
    __table_args__ = (UniqueConstraint("case_id", "version_number"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    sections: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}", nullable=False)
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    case: Mapped[CaseRecord] = relationship(back_populates="opinion_versions")


class CaseReview(Base):
    __tablename__ = "case_reviews"
    __table_args__ = (Index("ix_case_reviews_case_created", "case_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)
    stage: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    opinion_version_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("legal_opinion_versions.id"))
    comment: Mapped[str | None] = mapped_column(Text)
    signed_document_version: Mapped[int | None] = mapped_column(Integer)
    signed_document_hash: Mapped[str | None] = mapped_column(String(64))
    signature_version: Mapped[int | None] = mapped_column(Integer)
    signature_snapshot_key: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    case: Mapped[CaseRecord] = relationship(back_populates="reviews")


class UserSignature(Base):
    __tablename__ = "user_signatures"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    storage_key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    content_type: Mapped[str] = mapped_column(String(32), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class CaseRelatedLink(Base):
    __tablename__ = "case_related_links"
    __table_args__ = (
        UniqueConstraint("case_id", "related_case_id", name="uq_case_related_pair"),
        CheckConstraint("case_id <> related_case_id", name="ck_case_related_not_self"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    related_case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    added_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class LegalWorkCategory(Base):
    __tablename__ = "legal_work_categories"
    code: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_other: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="PROPOSED_TAXONOMY", nullable=False)


class LegalRequestType(Base):
    __tablename__ = "legal_request_types"
    code: Mapped[str] = mapped_column(String(100), primary_key=True)
    category_code: Mapped[str] = mapped_column(ForeignKey("legal_work_categories.code", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_other: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    __table_args__ = (UniqueConstraint("category_code", "name"),)


class TaxRegime(Base):
    __tablename__ = "tax_regimes"
    code: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class TaxType(Base):
    __tablename__ = "tax_types"
    code: Mapped[str] = mapped_column(String(100), primary_key=True)
    regime_code: Mapped[str] = mapped_column(ForeignKey("tax_regimes.code", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    __table_args__ = (UniqueConstraint("regime_code", "name"),)


class CaseLegalSource(Base):
    __tablename__ = "case_legal_sources"
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    law_or_regulation: Mapped[str] = mapped_column(String(240), nullable=False)
    reference_type: Mapped[str] = mapped_column(String(24), default="LEGISLATION", nullable=False)
    article: Mapped[str | None] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    library_document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("legal_library_documents.id", ondelete="SET NULL"), index=True)
    library_article_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("legal_library_articles.id", ondelete="SET NULL"), index=True)
    manually_added: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    exact_text: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(String(2048))
    language: Mapped[str | None] = mapped_column(String(32))
    additional_notes: Mapped[str | None] = mapped_column(Text)
    verified_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    case: Mapped[CaseRecord] = relationship(back_populates="legal_sources")


class CaseAttachment(Base):
    __tablename__ = "case_attachments"
    __table_args__ = (UniqueConstraint("storage_key"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(80), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    document_category: Mapped[str] = mapped_column(String(40), default="OTHER", nullable=False)
    document_date: Mapped[date | None] = mapped_column(Date)
    source_party: Mapped[str | None] = mapped_column(String(240))
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    extraction_status: Mapped[str] = mapped_column(String(16), default="PENDING", server_default="PENDING", nullable=False)
    extracted_text: Mapped[str | None] = mapped_column(Text)
    extraction_method: Mapped[str | None] = mapped_column(String(24))
    extraction_error: Mapped[str | None] = mapped_column(String(240))
    extraction_attempted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    uploaded_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    case: Mapped[CaseRecord] = relationship(back_populates="attachments")


class CaseDocumentLink(Base):
    __tablename__ = "case_document_links"
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    added_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    case: Mapped[CaseRecord] = relationship(back_populates="document_links")
