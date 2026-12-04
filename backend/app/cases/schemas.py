import uuid
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


PHONE_PATTERN = re.compile(r"^\+?[0-9][0-9\s().-]{5,24}$")
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class LegalSourceInput(BaseModel):
    law_or_regulation: str = Field(min_length=1, max_length=240)
    reference_type: Literal["LEGISLATION", "REGULATION", "JUDGMENT", "OPINION", "OTHER"] = "LEGISLATION"
    article: str | None = Field(default=None, max_length=120)
    description: str | None = None
    notes: str | None = None
    library_document_id: uuid.UUID | None = None
    library_article_id: uuid.UUID | None = None
    manually_added: bool = False
    exact_text: str | None = Field(default=None, max_length=100_000)
    summary: str | None = Field(default=None, max_length=10_000)
    source_url: str | None = Field(default=None, max_length=2048)
    language: str | None = Field(default=None, max_length=32)
    additional_notes: str | None = Field(default=None, max_length=10_000)

    @model_validator(mode="after")
    def validate_source_origin(self):
        if self.library_article_id and not self.library_document_id:
            raise ValueError("A library article must include its parent document")
        if self.manually_added and (self.library_document_id or self.library_article_id):
            raise ValueError("A manually added source cannot claim a central library record")
        return self


class CasePartyInput(BaseModel):
    role: Literal["REQUESTING_PARTY", "TAXPAYER", "CLAIMANT", "RESPONDENT", "THIRD_PARTY", "REPRESENTATIVE", "WITNESS"]
    roles: list[Literal["TAXPAYER", "CLAIMANT", "RESPONDENT", "THIRD_PARTY", "REPRESENTATIVE", "WITNESS"]] = Field(default_factory=list, max_length=6)
    name: str = Field(min_length=1, max_length=240)
    party_type: Literal["INDIVIDUAL", "ORGANISATION"] = "ORGANISATION"
    contact_email: EmailStr | None = None
    contact_telephone: str | None = Field(default=None, max_length=50)
    identifier: str | None = Field(default=None, max_length=120)
    identifier_type: Literal["TIN", "NATIONAL_ID", "PASSPORT", "COMPANY_REGISTRATION", "OTHER"] | None = None

    @field_validator("contact_email", mode="before")
    @classmethod
    def empty_party_email_is_optional(cls, value):
        if value == "":
            return None
        if value is not None and not EMAIL_PATTERN.fullmatch(str(value).strip()):
            raise ValueError("Enter a valid email address.")
        return value

    @field_validator("contact_telephone")
    @classmethod
    def validate_party_telephone(cls, value):
        if value is None or not value.strip():
            return None
        if not PHONE_PATTERN.fullmatch(value.strip()):
            raise ValueError("Enter a valid telephone number.")
        return value.strip()

    @model_validator(mode="after")
    def normalize_roles(self):
        if not self.roles and self.role != "REQUESTING_PARTY":
            self.roles = [self.role]
        if self.roles and self.role != self.roles[0]:
            self.role = self.roles[0]
        return self

    model_config = ConfigDict(from_attributes=True)


class CorrespondenceInput(BaseModel):
    correspondence_date: date
    direction: Literal["INCOMING", "OUTGOING"] = "INCOMING"
    sender: str = Field(min_length=1, max_length=240)
    recipient: str = Field(min_length=1, max_length=240)
    channel: Literal["EMAIL", "LETTER", "PORTAL", "PHONE", "MEETING", "OTHER"]
    reference_number: str | None = Field(default=None, max_length=120)
    subject: str = Field(min_length=1, max_length=240)
    document_id: uuid.UUID | None = None


class CorrespondenceResponse(CorrespondenceInput):
    id: uuid.UUID
    responsible_staff_id: uuid.UUID
    model_config = ConfigDict(from_attributes=True)


class CaseInput(BaseModel):
    registration_step: int = Field(default=0, ge=0, le=4)
    expected_version: int | None = Field(default=None, ge=1)
    assigned_officer_id: uuid.UUID | None = None
    supervisor_id: uuid.UUID | None = None
    source: Literal["EXTERNAL", "INTERNAL"] = "EXTERNAL"
    submitter_type: Literal["INDIVIDUAL", "ORGANISATION"] | None = None
    submitter_name: str | None = Field(default=None, max_length=240)
    contact_person: str | None = Field(default=None, max_length=200)
    contact_person_position: str | None = Field(default=None, max_length=160)
    email: EmailStr | None = None
    telephone: str | None = Field(default=None, max_length=50)
    address: str | None = None
    identification_reference: str | None = Field(default=None, max_length=120)
    requesting_department_id: uuid.UUID | None = None
    requesting_officer: str | None = Field(default=None, max_length=200)
    requesting_officer_position: str | None = Field(default=None, max_length=160)
    requesting_officer_email: EmailStr | None = None
    requesting_officer_telephone: str | None = Field(default=None, max_length=50)
    officer_contact: str | None = Field(default=None, max_length=320)
    internal_reference: str | None = Field(default=None, max_length=120)
    request_type: str = Field(default="", max_length=100)
    title: str = Field(default="", max_length=240)
    description: str = ""
    legal_question: str = ""
    received_date: date | None = None
    received_channel: Literal["OFFICIAL_LETTER", "EMAIL", "PHYSICAL_DELIVERY", "INTERNAL_CORRESPONDENCE", "COURT_DOCUMENT", "OTHER"] | None = None
    due_date: date | None = None
    tax_type: str | None = Field(default=None, max_length=120)
    tax_topic: str | None = Field(default=None, max_length=160)
    tax_period: str | None = Field(default=None, max_length=120)
    financial_year: str | None = Field(default=None, max_length=20)
    amount_in_dispute: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    tax_context: str | None = None
    legal_sources: list[LegalSourceInput] = Field(default_factory=list, max_length=30)
    requesting_party_name: str | None = Field(default=None, max_length=240)
    division_id: uuid.UUID | None = None
    legal_work_category_code: str | None = Field(default=None, max_length=80)
    request_type_code: str | None = Field(default=None, max_length=100)
    other_request_explanation: str | None = None
    background_facts: str | None = None
    additional_legal_questions: list[str] = Field(default_factory=list, max_length=20)
    requested_assistance: str | None = None
    expected_deliverable: str | None = Field(default=None, max_length=200)
    previous_actions: str | None = None
    incoming_reference: str | None = Field(default=None, max_length=120)
    affected_parties: list[CasePartyInput] = Field(default_factory=list, max_length=30)
    tax_related: bool = False
    tax_regime_code: str | None = Field(default=None, max_length=80)
    tax_type_codes: list[str] = Field(default_factory=list, max_length=20)
    tax_periods: list[str] = Field(default_factory=list, max_length=20)
    transaction_reference: str | None = Field(default=None, max_length=160)
    disputed_principal: Decimal | None = Field(default=None, ge=0)
    disputed_penalties: Decimal | None = Field(default=None, ge=0)
    disputed_interest: Decimal | None = Field(default=None, ge=0)
    priority: Literal["ROUTINE", "URGENT", "CRITICAL"] = "ROUTINE"
    priority_reason: str | None = None
    statutory_deadline: date | None = None
    deadline_basis: str | None = None
    triggering_event_date: date | None = None
    deadline_verified_by: str | None = Field(default=None, max_length=200)
    hearing_date: date | None = None
    internal_target_date: date | None = None
    confidentiality: Literal["INTERNAL", "CONFIDENTIAL", "HIGHLY_CONFIDENTIAL", "RESTRICTED_LEGAL"] = "INTERNAL"
    privilege_reviewed: bool = False
    legal_privileged: bool = False
    continuation_of_case_id: uuid.UUID | None = None
    other_related_case_references: list[str] = Field(default_factory=list, max_length=20)
    court_name: str | None = Field(default=None, max_length=200)
    court_case_reference: str | None = Field(default=None, max_length=120)
    litigation_stage: str | None = Field(default=None, max_length=80)
    contract_counterparty: str | None = Field(default=None, max_length=240)
    contract_value: Decimal | None = Field(default=None, ge=0)
    contract_version: str | None = Field(default=None, max_length=80)
    draft_instrument_name: str | None = Field(default=None, max_length=240)
    draft_instrument_version: str | None = Field(default=None, max_length=80)
    proposed_change_purpose: str | None = None
    proposed_effective_date: date | None = None
    tax_decision_date: date | None = None
    objection_received_date: date | None = None
    correspondence: list[CorrespondenceInput] = Field(default_factory=list, max_length=30)

    @field_validator("email", mode="before")
    @classmethod
    def empty_submitter_email_is_optional(cls, value):
        if value == "":
            return None
        if value is not None and not EMAIL_PATTERN.fullmatch(str(value).strip()):
            raise ValueError("Enter a valid email address.")
        return value

    @field_validator("telephone")
    @classmethod
    def validate_submitter_telephone(cls, value):
        if value is None or not value.strip():
            return None
        if not PHONE_PATTERN.fullmatch(value.strip()):
            raise ValueError("Enter a valid telephone number.")
        return value.strip()

    @field_validator("requesting_officer_email", mode="before")
    @classmethod
    def empty_requester_email_is_optional(cls, value):
        if value == "":
            return None
        if value is not None and not EMAIL_PATTERN.fullmatch(str(value).strip()):
            raise ValueError("Enter a valid email address.")
        return value

    @field_validator("requesting_officer_telephone")
    @classmethod
    def validate_requester_telephone(cls, value):
        if value is None or not value.strip():
            return None
        if not PHONE_PATTERN.fullmatch(value.strip()):
            raise ValueError("Enter a valid telephone number.")
        return value.strip()

    @field_validator("officer_contact")
    @classmethod
    def validate_officer_contact(cls, value):
        if value is None or not value.strip():
            return None
        contact = value.strip()
        if not EMAIL_PATTERN.fullmatch(contact) and not PHONE_PATTERN.fullmatch(contact):
            raise ValueError("Enter a valid official email address or telephone number.")
        return contact

    @model_validator(mode="after")
    def check_source_fields(self):
        external_fields = (self.submitter_type, self.submitter_name, self.contact_person, self.contact_person_position, self.email, self.telephone, self.address, self.identification_reference)
        internal_fields = (self.requesting_department_id, self.division_id, self.requesting_officer, self.officer_contact, self.requesting_officer_position, self.requesting_officer_email, self.requesting_officer_telephone, self.internal_reference)
        if self.source == "EXTERNAL" and any(internal_fields):
            raise ValueError("External cases cannot include internal requesting-department fields")
        if self.source == "INTERNAL" and any(external_fields):
            raise ValueError("Internal cases cannot include external submitter fields")
        if self.priority in {"URGENT", "CRITICAL"} and not (self.priority_reason or "").strip():
            raise ValueError("Explain why urgent or critical priority is needed")
        if self.statutory_deadline and not all((self.deadline_basis, self.triggering_event_date, self.deadline_verified_by)):
            raise ValueError("A statutory deadline requires its legal basis, triggering event date, and verifier")
        if not self.tax_related and (self.tax_regime_code or self.tax_type_codes):
            raise ValueError("Tax regime and tax types are only allowed for tax-related matters")
        if not self.tax_related and self.tax_periods:
            raise ValueError("Tax periods are only allowed for tax-related matters")
        if self.legal_privileged and not self.privilege_reviewed:
            raise ValueError("Legal privilege must be reviewed before it is designated")
        return self


class AssignmentInput(BaseModel):
    assigned_officer_id: uuid.UUID
    supervisor_id: uuid.UUID


class LegalOpinionInput(BaseModel):
    body: str | None = Field(default=None, min_length=20, max_length=100000)
    legal_framework: str = Field(default="", max_length=25000)
    legal_analysis: str = Field(default="", max_length=25000)
    conclusion: str = Field(default="", max_length=25000)
    recommendations: str = Field(default="", max_length=25000)

    @model_validator(mode="after")
    def require_opinion_content(self):
        if not (self.body or "").strip() and not any((self.legal_framework, self.legal_analysis, self.conclusion, self.recommendations)):
            raise ValueError("Enter at least one Legal Opinion section before saving.")
        return self


class ApprovalActionInput(BaseModel):
    action: Literal["APPROVE", "RETURN_FOR_CORRECTION", "SIGN"]
    comment: str | None = Field(default=None, max_length=10000)

    @model_validator(mode="after")
    def validate_comment(self):
        if self.action == "RETURN_FOR_CORRECTION" and not (self.comment or "").strip():
            raise ValueError("Provide a reason when returning a case for correction.")
        return self


class RelatedCaseQuery(BaseModel):
    case_id: uuid.UUID | None = None
    title: str = Field(default="", max_length=240)
    description: str = Field(default="", max_length=12000)
    legal_question: str = Field(default="", max_length=6000)
    additional_legal_questions: list[str] = Field(default_factory=list, max_length=20)
    previous_actions: str = Field(default="", max_length=6000)
    tax_topic: str = Field(default="", max_length=160)
    tax_periods: list[str] = Field(default_factory=list, max_length=20)
    request_type_code: str | None = Field(default=None, max_length=100)
    legal_work_category_code: str | None = Field(default=None, max_length=80)
    tax_type_codes: list[str] = Field(default_factory=list, max_length=40)
    legal_citations: list[str] = Field(default_factory=list, max_length=40)
    document_terms: list[str] = Field(default_factory=list, max_length=80)


class HistoricalDocumentInput(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    category: Literal["INCOMING_REQUEST", "LEGAL_OPINION", "OUTGOING_RESPONSE", "SUPPORTING_DOCUMENT"]
    description: str = Field(default="", max_length=1000)
    document_date: date | None = None


class HistoricalLegalSourceInput(BaseModel):
    law_or_regulation: str = Field(min_length=1, max_length=240)
    article: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=2000)


class HistoricalCaseImportInput(BaseModel):
    source_key: str = Field(min_length=4, max_length=100, pattern=r"^[a-z0-9-]+$")
    source: Literal["EXTERNAL", "INTERNAL"]
    historical_status: Literal["RESPONSE_RECORDED", "VERIFICATION_REQUIRED"]
    title: str = Field(min_length=4, max_length=240)
    request_type: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=20, max_length=12000)
    legal_question: str = Field(min_length=10, max_length=6000)
    received_date: date | None = None
    received_channel: Literal["OFFICIAL_LETTER", "EMAIL", "PHYSICAL_DELIVERY", "INTERNAL_CORRESPONDENCE", "COURT_DOCUMENT", "OTHER"] | None = None
    submitter_type: Literal["INDIVIDUAL", "ORGANISATION"] | None = None
    submitter_name: str | None = Field(default=None, max_length=240)
    requesting_party_name: str | None = Field(default=None, max_length=240)
    requesting_officer: str | None = Field(default=None, max_length=200)
    requesting_officer_position: str | None = Field(default=None, max_length=160)
    financial_year: str | None = Field(default=None, max_length=20)
    tax_type: str | None = Field(default=None, max_length=120)
    tax_topic: str | None = Field(default=None, max_length=160)
    tax_related: bool = False
    historical_evidence: list[dict] = Field(default_factory=list, max_length=20)
    documents: list[HistoricalDocumentInput] = Field(min_length=1, max_length=10)
    legal_sources: list[HistoricalLegalSourceInput] = Field(default_factory=list, max_length=20)


class LegalOpinionResponse(BaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    version_number: int
    body: str
    sections: dict = Field(default_factory=dict)
    created_by_id: uuid.UUID
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class CaseReviewResponse(BaseModel):
    id: uuid.UUID
    stage: str
    action: str
    actor_id: uuid.UUID
    opinion_version_id: uuid.UUID | None
    comment: str | None
    signed_document_version: int | None = None
    signed_document_hash: str | None = None
    signature_version: int | None = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class CaseActivityResponse(BaseModel):
    id: uuid.UUID
    actor_id: uuid.UUID
    event_type: str
    details: dict
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class LegalSourceResponse(LegalSourceInput):
    id: uuid.UUID
    verified_by_id: uuid.UUID | None = None
    verified_at: datetime | None = None
    model_config = ConfigDict(from_attributes=True)


class AttachmentResponse(BaseModel):
    id: uuid.UUID
    original_filename: str
    content_type: str
    size_bytes: int
    description: str | None
    document_category: str
    document_date: date | None
    source_party: str | None
    version_number: int
    extraction_status: Literal["PENDING", "COMPLETED", "FAILED"] = "PENDING"
    extraction_method: str | None = None
    extraction_error: str | None = None
    extraction_attempted_at: datetime | None = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class CaseDocumentLinkInput(BaseModel):
    title: str | None = Field(default=None, max_length=240)
    url: str = Field(min_length=8, max_length=2048)
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("title", "url", mode="before")
    @classmethod
    def trim_document_link_fields(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("url")
    @classmethod
    def validate_document_link_url(cls, value: str):
        from urllib.parse import urlsplit
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Enter a valid http or https document link.")
        return value


class CaseDocumentLinkUpdate(BaseModel):
    url: str = Field(min_length=8, max_length=2048)

    @field_validator("url", mode="before")
    @classmethod
    def trim_url(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str):
        from urllib.parse import urlsplit
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Enter a valid http or https document link.")
        return value


class CaseDocumentLinkResponse(CaseDocumentLinkInput):
    id: uuid.UUID
    added_by_id: uuid.UUID
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class CasePartyResponse(CasePartyInput):
    id: uuid.UUID
    contact_email: str | None = None
    model_config = ConfigDict(from_attributes=True)


class CaseResponse(BaseModel):
    id: uuid.UUID
    reference: str | None
    status: str
    workflow_stage: str | None = None
    record_origin: Literal["WORKFLOW", "HISTORICAL"] = "WORKFLOW"
    historical_status: Literal["COMPLETED", "RESPONSE_RECORDED", "VERIFICATION_REQUIRED"] | None = None
    historical_evidence: list[dict] = Field(default_factory=list)
    registration_step: int
    version: int
    source: str
    submitter_type: str | None
    submitter_name: str | None
    contact_person: str | None
    contact_person_position: str | None
    email: str | None
    telephone: str | None
    address: str | None
    identification_reference: str | None
    requesting_department_id: uuid.UUID | None
    requesting_officer: str | None
    requesting_officer_position: str | None
    requesting_officer_email: str | None
    requesting_officer_telephone: str | None
    officer_contact: str | None
    internal_reference: str | None
    request_type: str
    title: str
    description: str
    legal_question: str
    received_date: date | None
    received_channel: str | None
    due_date: date | None
    tax_type: str | None
    tax_topic: str | None
    tax_period: str | None
    financial_year: str | None
    amount_in_dispute: Decimal | None
    currency: str | None
    tax_context: str | None
    requesting_party_name: str | None
    registrar_name: str | None = None
    assigned_officer_name: str | None = None
    division_id: uuid.UUID | None
    legal_work_category_code: str | None
    request_type_code: str | None
    other_request_explanation: str | None
    background_facts: str | None
    additional_legal_questions: list[str]
    requested_assistance: str | None
    expected_deliverable: str | None
    previous_actions: str | None
    incoming_reference: str | None
    affected_parties: list[CasePartyResponse]
    tax_related: bool
    tax_regime_code: str | None
    tax_type_codes: list[str]
    tax_periods: list[str]
    transaction_reference: str | None
    disputed_principal: Decimal | None
    disputed_penalties: Decimal | None
    disputed_interest: Decimal | None
    priority: str
    priority_reason: str | None
    statutory_deadline: date | None
    deadline_basis: str | None
    triggering_event_date: date | None
    deadline_verified_by: str | None
    hearing_date: date | None
    internal_target_date: date | None
    confidentiality: str
    privilege_reviewed: bool
    legal_privileged: bool
    continuation_of_case_id: uuid.UUID | None
    other_related_case_references: list[str]
    court_name: str | None
    court_case_reference: str | None
    litigation_stage: str | None
    contract_counterparty: str | None
    contract_value: Decimal | None
    contract_version: str | None
    draft_instrument_name: str | None
    draft_instrument_version: str | None
    proposed_change_purpose: str | None
    proposed_effective_date: date | None
    tax_decision_date: date | None
    objection_received_date: date | None
    correspondence: list[CorrespondenceResponse]
    activities: list[CaseActivityResponse] = Field(default_factory=list)
    registrar_id: uuid.UUID
    assigned_officer_id: uuid.UUID | None
    supervisor_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    submitted_at: datetime | None
    legal_sources: list[LegalSourceResponse]
    attachments: list[AttachmentResponse]
    document_links: list[CaseDocumentLinkResponse] = Field(default_factory=list)
    model_config = ConfigDict(from_attributes=True)
