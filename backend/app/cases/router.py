import base64
import hashlib
import html
import re
import logging
import uuid
from difflib import SequenceMatcher
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool
from sqlalchemy import exists, func, literal_column, or_, select, update
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError
from sqlalchemy.orm.exc import StaleDataError
from sqlalchemy.orm import aliased, selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user
from app.departments.models import Department
from app.security.rbac import ASSIGNED_STAFF, COMMISSIONER, COMMISSIONER_GENERAL, DIRECTOR, SUPERVISOR
from app.users.models import User
from app.cases.document_extraction import DOCX_MIME, extract_document, is_valid_docx
from app.cases.models import CaseActivity, CaseAttachment, CaseDocumentLink, CaseCorrespondence, CaseLegalSource, CaseParty, CaseRecord, CaseRelatedLink, CaseReview, LegalOpinionVersion, LegalRequestType, LegalWorkCategory, TaxRegime, TaxType, UserSignature
from app.cases.schemas import ApprovalActionInput, AssignmentInput, AttachmentResponse, CaseDocumentLinkInput, CaseDocumentLinkUpdate, CaseInput, CaseResponse, CaseReviewResponse, HistoricalCaseImportInput, LegalOpinionInput, LegalOpinionResponse, LegalSourceInput, LegalSourceResponse, RelatedCaseQuery
from app.legal_library.models import LibraryArticle, LibraryDocument
from app.audit.service import write_audit

router = APIRouter(prefix="/cases", tags=["case management"])
admin_cases_router = APIRouter(prefix="/admin/cases", tags=["admin case management"])
logger = logging.getLogger(__name__)
ALLOWED_TYPES = {"application/pdf": ".pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx", "image/jpeg": ".jpg", "image/png": ".png", "text/plain": ".txt"}
SAFE_FILENAME = re.compile(r"[^A-Za-z0-9._ -]")
CASE_ROLES = (ASSIGNED_STAFF, SUPERVISOR, DIRECTOR, COMMISSIONER, COMMISSIONER_GENERAL)
ASSIGNMENT_ROLES = (SUPERVISOR, DIRECTOR, COMMISSIONER)
APPROVAL_STAGES = ("ASSIGNED_STAFF", "SUPERVISOR", "DIRECTOR", "COMMISSIONER", "COMMISSIONER_GENERAL")
FILE_SIGNATURES = {
    "application/pdf": lambda data: data.startswith(b"%PDF-"),
    DOCX_MIME: is_valid_docx,
    "image/jpeg": lambda data: data.startswith(b"\xff\xd8\xff"),
    "image/png": lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
    "text/plain": lambda data: b"\x00" not in data,
}


def can_access(case: CaseRecord, user: User) -> bool:
    if user.role == "ADMIN":
        return True
    if case.record_origin == "HISTORICAL" and user.role in CASE_ROLES:
        return True
    if user.id in {case.registrar_id, case.assigned_officer_id, case.supervisor_id}:
        return True
    if case.workflow_stage == user.role and user.role in {DIRECTOR, COMMISSIONER, COMMISSIONER_GENERAL}:
        return True
    return any(review.actor_id == user.id for review in case.reviews)


async def get_case(db: AsyncSession, case_id: uuid.UUID) -> CaseRecord:
    result = await db.execute(select(CaseRecord).options(selectinload(CaseRecord.legal_sources), selectinload(CaseRecord.attachments), selectinload(CaseRecord.document_links), selectinload(CaseRecord.affected_parties), selectinload(CaseRecord.correspondence), selectinload(CaseRecord.activities)).where(CaseRecord.id == case_id).execution_options(populate_existing=True))
    case = result.scalar_one_or_none()
    if case is None or case.status == "DELETED":
        raise HTTPException(status_code=404, detail="Case not found")
    return case


def require_case_role(user: User) -> None:
    if user.role not in CASE_ROLES:
        raise HTTPException(status_code=403, detail="Case registration permission required")


def require_access(case: CaseRecord, user: User) -> None:
    if not can_access(case, user):
        raise HTTPException(status_code=404, detail="Case not found")


def private_document_path(storage_key: str) -> Path:
    """Resolve only opaque UUID keys beneath the configured private storage root."""
    if not re.fullmatch(r"[0-9a-f]{32}", storage_key):
        raise HTTPException(status_code=404, detail="Document file is unavailable")
    root = settings.case_upload_dir.resolve()
    path = (root / storage_key).resolve()
    if path.parent != root:
        raise HTTPException(status_code=404, detail="Document file is unavailable")
    return path


def _tokens(value: str | None) -> set[str]:
    return {token for token in re.findall(r"[\w]+", (value or "").casefold()) if len(token) > 2}


def _jaccard(left: set[str], right: set[str]) -> float:
    union = left | right
    return len(left & right) / len(union) if union else 0.0


def _trigrams(value: str) -> set[str]:
    normalized = "  " + " ".join(sorted(_tokens(value))) + "  "
    return {normalized[index:index + 3] for index in range(max(0, len(normalized) - 2))}


def _text_similarity(left: str | None, right: str | None) -> float:
    """Jaccard token/trigram blend; set-based to prevent repeated-word inflation."""
    left_tokens, right_tokens = _tokens(left), _tokens(right)
    if not left_tokens or not right_tokens:
        return 0.0
    token_score = _jaccard(left_tokens, right_tokens)
    trigram_score = _jaccard(_trigrams(left or ""), _trigrams(right or ""))
    return 0.6 * token_score + 0.4 * trigram_score


def _citation_similarity(query_citations: list[str], case: CaseRecord) -> float:
    if not query_citations:
        return 0.0
    queried = [(" ".join(sorted(_tokens(citation))), _tokens(citation)) for citation in query_citations]
    stored = [(" ".join(sorted(_tokens(f"{source.law_or_regulation} {source.article or ''}"))), _tokens(f"{source.law_or_regulation} {source.article or ''}"), _tokens(source.law_or_regulation)) for source in case.legal_sources]
    if not stored:
        return 0.0
    scores = []
    for query_key, query_tokens in queried:
        best = 0.0
        query_statute = query_tokens - {token for token in query_tokens if token.isdigit()}
        for stored_key, stored_tokens, stored_statute in stored:
            if query_key == stored_key:
                best = max(best, 1.0)
            elif query_statute and query_statute == stored_statute:
                best = max(best, 0.55)
            else:
                best = max(best, 0.5 * _jaccard(query_tokens, stored_tokens))
        scores.append(best)
    return sum(scores) / len(scores)


def _related_score(query: RelatedCaseQuery, candidate: CaseRecord, document_content: str = "") -> tuple[float, list[str]]:
    """0–100 ranking using the agreed Q/F/L/T/D/C/X weighting."""
    questions = " ".join([query.legal_question, *query.additional_legal_questions])
    candidate_questions = " ".join([candidate.legal_question, *(candidate.additional_legal_questions or [])])
    facts = " ".join(filter(None, [query.description, query.title]))
    candidate_facts = " ".join(filter(None, [candidate.background_facts, candidate.description, candidate.title]))
    q_score = _text_similarity(questions, candidate_questions)
    f_score = _text_similarity(facts, candidate_facts)
    l_score = _citation_similarity(query.legal_citations, candidate)
    tax_type_score = _jaccard(set(query.tax_type_codes), set(candidate.tax_type_codes or []))
    tax_topic_score = _text_similarity(query.tax_topic, candidate.tax_topic)
    tax_period_score = _jaccard(set(query.tax_periods), set(candidate.tax_periods or []))
    t_score = 0.45 * tax_topic_score + 0.35 * tax_type_score + 0.20 * tax_period_score
    d_score = _text_similarity(query.previous_actions, candidate.previous_actions)
    category_score = float(bool(query.legal_work_category_code) and query.legal_work_category_code == candidate.legal_work_category_code)
    assistance_score = float(bool(query.request_type_code) and query.request_type_code == candidate.request_type_code)
    c_score = 0.5 * category_score + 0.5 * assistance_score
    x_score = _text_similarity(" ".join(query.document_terms), document_content)
    factors = [("Legal question", q_score, 0.25), ("Facts and background", f_score, 0.20), ("Legal sources and provisions", l_score, 0.20), ("Tax context", t_score, 0.15), ("Previous decisions and actions", d_score, 0.10), ("Case category and assistance", c_score, 0.05), ("Supporting text documents", x_score, 0.05)]
    reasons = [label for label, value, _ in sorted(factors, key=lambda factor: factor[1] * factor[2], reverse=True) if value >= 0.15]
    return sum(value * weight for _, value, weight in factors) * 100, reasons


def _text_document_content(attachments: list[CaseAttachment]) -> str:
    # Keep ranking work bounded even when a case has many large attachments.
    return " ".join(attachment.extracted_text[:12000] for attachment in attachments if attachment.extraction_status == "COMPLETED" and attachment.extracted_text)[:60000]


async def apply_data(db: AsyncSession, case: CaseRecord, data: CaseInput, current_user: User) -> None:
    values = data.model_dump(exclude={"legal_sources", "affected_parties", "correspondence", "registration_step", "expected_version", "assigned_officer_id", "supervisor_id"})
    case.updated_at = datetime.now(timezone.utc)
    if values.get("amount_in_dispute") is not None:
        values["amount_in_dispute"] = values["amount_in_dispute"]
    for key, value in values.items():
        setattr(case, key, value)
    assignment_fields = {"assigned_officer_id", "supervisor_id"} & data.model_fields_set
    if assignment_fields:
        await validate_assignment_selection(db, data.assigned_officer_id, data.supervisor_id, current_user, require_both=False, allow_registrar_draft=case.status == "DRAFT" and case.registrar_id == current_user.id)
        case.assigned_officer_id = data.assigned_officer_id
        case.supervisor_id = data.supervisor_id
    case.registration_step = data.registration_step
    case.requesting_party_name = data.requesting_party_name or (data.submitter_name if data.source == "EXTERNAL" else None)
    if data.tax_related:
        total = sum((amount or 0) for amount in (data.disputed_principal, data.disputed_penalties, data.disputed_interest))
        case.amount_in_dispute = total
    for source in data.legal_sources:
        if source.library_article_id:
            article = await db.get(LibraryArticle, source.library_article_id)
            if article is None or article.is_archived or article.verification_status != "VERIFIED":
                raise HTTPException(status_code=422, detail="Choose an active, verified Legal Library article")
            if source.library_document_id and article.document_id != source.library_document_id:
                raise HTTPException(status_code=422, detail="The selected article does not belong to the chosen Legal Library document")
        if source.library_document_id:
            document = await db.get(LibraryDocument, source.library_document_id)
            if document is None or (not document.is_archived and document.import_status != "PUBLISHED"):
                raise HTTPException(status_code=422, detail="Choose a published Legal Library document")
    case.legal_sources.clear()
    case.legal_sources.extend(CaseLegalSource(**source.model_dump()) for source in data.legal_sources)
    case.affected_parties.clear()
    case.affected_parties.extend(CaseParty(**party.model_dump()) for party in data.affected_parties)
    case.correspondence.clear()
    for item in data.correspondence:
        correspondence = item.model_dump()
        if correspondence["document_id"]:
            document = await db.get(CaseAttachment, correspondence["document_id"])
            if not document or document.case_id != case.id:
                raise HTTPException(status_code=422, detail="Correspondence documents must belong to this case")
        case.correspondence.append(CaseCorrespondence(**correspondence, responsible_staff_id=current_user.id))
    if data.requesting_department_id:
        department = await db.get(Department, data.requesting_department_id)
        if department is None or not department.is_active or department.unit_type not in {"DEPARTMENT", "EXECUTIVE_OFFICE"}:
            raise HTTPException(status_code=422, detail="Select an active department or executive office")
        if data.source == "INTERNAL" and not case.requesting_party_name:
            case.requesting_party_name = department.name
    if data.division_id:
        division = await db.get(Department, data.division_id)
        if division is None or not division.is_active or division.unit_type not in {"DIVISION", "UNIT"}:
            raise HTTPException(status_code=422, detail="Select an active division or unit")
        if not data.requesting_department_id or division.parent_id != data.requesting_department_id:
            raise HTTPException(status_code=422, detail="The selected division must belong to the requesting department")
    if data.legal_work_category_code and data.request_type_code:
        category = await db.get(LegalWorkCategory, data.legal_work_category_code) if data.legal_work_category_code else None
        request_type = await db.get(LegalRequestType, data.request_type_code) if data.request_type_code else None
        if not category or not category.is_active or not request_type or not request_type.is_active or request_type.category_code != category.code:
            raise HTTPException(status_code=422, detail="Choose a request type from the selected active legal-work category")
        values["request_type"] = request_type.name
        case.request_type = request_type.name
    if data.tax_related and (data.tax_regime_code or data.tax_type_codes):
        regime = await db.get(TaxRegime, data.tax_regime_code) if data.tax_regime_code else None
        if data.tax_regime_code and (not regime or not regime.is_active):
            raise HTTPException(status_code=422, detail="Choose an active tax regime")
        if data.tax_type_codes and (not regime or not regime.is_active):
            raise HTTPException(status_code=422, detail="Choose an active tax regime before selecting tax types")
        tax_result = await db.execute(select(TaxType.code).where(TaxType.code.in_(data.tax_type_codes), TaxType.regime_code == regime.code, TaxType.is_active.is_(True)))
        if len(list(tax_result.scalars())) != len(set(data.tax_type_codes)):
            raise HTTPException(status_code=422, detail="One or more tax types are unavailable in the selected regime")
        if any(code.endswith("OTHER_TAX_OR_STATUTORY_REVENUE_EXPLAIN") for code in data.tax_type_codes) and not (data.tax_context or "").strip():
            raise HTTPException(status_code=422, detail="Explain the other tax or statutory revenue")
    if data.legal_privileged and (current_user.role not in {SUPERVISOR, DIRECTOR, COMMISSIONER, COMMISSIONER_GENERAL} or not data.privilege_reviewed):
        raise HTTPException(status_code=403, detail="Only an authorised legal reviewer may designate legal privilege after review")


def validate_for_submission(case: CaseRecord) -> None:
    required = [case.request_type, case.title, case.description, case.legal_question]
    if not all(value and value.strip() for value in required):
        raise HTTPException(status_code=422, detail="Complete request type, title, description, and legal question before submission")
    if not case.legal_work_category_code or not case.request_type_code:
        raise HTTPException(status_code=422, detail="Choose a legal-work category and specific request type")
    if case.request_type_code.endswith("OTHER_LEGAL_MATTER") and not (case.other_request_explanation or "").strip():
        raise HTTPException(status_code=422, detail="Explain the other legal matter before submission")
    if case.tax_related and (not case.tax_regime_code or not case.tax_type_codes):
        raise HTTPException(status_code=422, detail="Tax-related matters need a tax regime and at least one tax type")
    if not case.received_date or not case.received_channel:
        raise HTTPException(status_code=422, detail="Enter the date received and how the request arrived")
    if not case.assigned_officer_id or not case.supervisor_id:
        raise HTTPException(status_code=422, detail="Select both a Legal Officer and a Supervising Officer before registration")
    if case.source == "EXTERNAL":
        if not case.submitter_type or not case.submitter_name or not (case.email or case.telephone):
            raise HTTPException(status_code=422, detail="External cases need a submitter name, type, and email or telephone")
    elif case.source == "INTERNAL":
        if not case.requesting_department_id or not case.requesting_officer:
            raise HTTPException(status_code=422, detail="Internal cases need a requesting department and officer")
        if not (case.requesting_officer_email or case.requesting_officer_telephone or case.officer_contact):
            raise HTTPException(status_code=422, detail="Enter an email address or telephone number for the requesting officer")
    else:
        raise HTTPException(status_code=422, detail="Choose a valid case source")


async def validate_assignment_selection(db: AsyncSession, officer_id: uuid.UUID | None, supervisor_id: uuid.UUID | None, actor: User, *, require_both: bool, allow_registrar_draft: bool = False) -> tuple[User | None, User | None]:
    if require_both and (officer_id is None or supervisor_id is None):
        raise HTTPException(status_code=422, detail="Select both a Legal Officer and a Supervising Officer before registration")
    if officer_id is None and supervisor_id is None:
        return None, None
    if actor.role not in ASSIGNMENT_ROLES and not (allow_registrar_draft and actor.role == ASSIGNED_STAFF):
        raise HTTPException(status_code=403, detail="Your role does not include case assignment permission")
    officer = await db.get(User, officer_id) if officer_id else None
    supervisor = await db.get(User, supervisor_id) if supervisor_id else None
    if officer_id and (not officer or not officer.is_active or officer.role != ASSIGNED_STAFF):
        raise HTTPException(status_code=422, detail="Choose an active Legal Officer")
    if supervisor_id and (not supervisor or not supervisor.is_active or supervisor.role != SUPERVISOR):
        raise HTTPException(status_code=422, detail="Choose an active Supervising Officer")
    if officer and supervisor and officer.id == supervisor.id:
        raise HTTPException(status_code=422, detail="Legal Officer and Supervising Officer must be different people")
    return officer, supervisor


@router.get("/catalogues")
async def catalogues(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    del current_user
    try:
        departments_result = await db.execute(select(Department).where(Department.is_active.is_(True)).order_by(Department.unit_type, Department.name))
        departments = list(departments_result.scalars())
        categories_result = await db.execute(select(LegalWorkCategory).where(LegalWorkCategory.is_active.is_(True)).order_by(LegalWorkCategory.name))
        types_result = await db.execute(select(LegalRequestType).where(LegalRequestType.is_active.is_(True)).order_by(LegalRequestType.name))
        regimes_result = await db.execute(select(TaxRegime).where(TaxRegime.is_active.is_(True)).order_by(TaxRegime.name))
        taxes_result = await db.execute(select(TaxType).where(TaxType.is_active.is_(True)).order_by(TaxType.name))
    except ProgrammingError:
        logger.exception("Catalogue query failed because the database schema may be behind the application")
        await db.rollback()
        raise HTTPException(status_code=500, detail="The case catalogue database schema is incomplete. Apply the pending database migration before loading case options.") from None
    except OperationalError:
        logger.exception("Catalogue query failed because the database connection is unavailable")
        await db.rollback()
        raise HTTPException(status_code=503, detail="The case catalogue database is unavailable. Check the backend database connection and try again.") from None
    request_types = list(types_result.scalars())
    tax_types = list(taxes_result.scalars())
    def unit_data(unit: Department):
        return {"id": str(unit.id), "name": unit.name, "code": unit.code, "is_sample": unit.is_sample, "unit_type": unit.unit_type, "parent_id": str(unit.parent_id) if unit.parent_id else None, "verification_status": unit.verification_status}
    return {
        "request_types": [{"code": item.code, "category_code": item.category_code, "name": item.name, "is_other": item.is_other} for item in request_types],
        "legal_work_categories": [{"code": item.code, "name": item.name, "is_other": item.is_other, "verification_status": item.verification_status} for item in categories_result.scalars()],
        "tax_regimes": [{"code": regime.code, "name": regime.name, "tax_types": [{"code": item.code, "name": item.name} for item in tax_types if item.regime_code == regime.code]} for regime in regimes_result.scalars()],
        "tax_types": [{"code": item.code, "regime_code": item.regime_code, "name": item.name} for item in tax_types],
        "tax_topics": [],
        "departments": [unit_data(unit) for unit in departments if unit.unit_type in {"DEPARTMENT", "EXECUTIVE_OFFICE"}],
        "organizational_units": [unit_data(unit) for unit in departments],
        "catalogue_notice": "Organisational names are a provisional public-reference catalogue awaiting confirmation against RRA's current internal directory. Legal-work categories are a proposed UMURAGE taxonomy.",
    }

@router.get("/assignees")
async def assignees(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if current_user.role not in ASSIGNMENT_ROLES and current_user.role not in {"ADMIN", ASSIGNED_STAFF}:
        raise HTTPException(status_code=403, detail="Assignment permission required")
    result = await db.execute(select(User).where(User.is_active.is_(True), User.role.in_([ASSIGNED_STAFF, SUPERVISOR])).order_by(User.full_name))
    return [{"id": str(u.id), "full_name": u.full_name, "role": u.role, "department_id": str(u.department_id) if u.department_id else None} for u in result.scalars()]


@router.post("", response_model=CaseResponse, status_code=201)
async def create_case(data: CaseInput, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    if current_user.role != ASSIGNED_STAFF:
        raise HTTPException(status_code=403, detail="Only a Legal Officer may register a case")
    case = CaseRecord(registrar_id=current_user.id, status="DRAFT", source=data.source, request_type=data.request_type, title=data.title, description=data.description, legal_question=data.legal_question, legal_sources=[], affected_parties=[], attachments=[], correspondence=[], activities=[])
    db.add(case)
    await apply_data(db, case, data, current_user)
    from app.audit.service import write_audit
    write_audit(db, actor=current_user, action_type="CASE_DRAFT_CREATED", entity_type="Case", entity_id=case.id, entity_reference=case.title, details={"registration_step": data.registration_step})
    await db.commit()
    return await get_case(db, case.id)


@router.post("/historical/import", response_model=CaseResponse, status_code=201)
async def import_historical_case(metadata: str = Form(...), files: list[UploadFile] = File(...), db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Import a read-only historical case without manufacturing UMURAGE reviews."""
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Only an administrator can import a historical case.")
    try:
        data = HistoricalCaseImportInput.model_validate_json(metadata)
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Historical case details are invalid.") from exc
    existing = await db.scalar(select(CaseRecord).where(CaseRecord.historical_source_key == data.source_key))
    if existing is not None:
        raise HTTPException(status_code=409, detail="This historical source key has already been imported.")
    if len(files) != len(data.documents):
        raise HTTPException(status_code=422, detail="Each source document must have matching document details.")

    details = {document.filename: document for document in data.documents}
    validated: list[tuple[UploadFile, str, bytes, object]] = []
    total_bytes = 0
    for file in files:
        filename = Path(file.filename or "").name
        document = details.get(filename)
        safe_name = SAFE_FILENAME.sub("_", filename).strip(" ._")[:255]
        if document is None or filename in {item[0].filename for item in validated} or safe_name in {item[1] for item in validated}:
            raise HTTPException(status_code=422, detail="Document names must match the supplied historical document details exactly.")
        contents = await file.read(settings.case_upload_max_bytes + 1)
        if not contents or len(contents) > settings.case_upload_max_bytes:
            raise HTTPException(status_code=413, detail=f"{safe_name} is empty or exceeds the per-file size limit.")
        total_bytes += len(contents)
        if total_bytes > 30 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Historical case documents exceed the combined size limit.")
        content_type = file.content_type or "application/octet-stream"
        valid_pdf = safe_name.lower().endswith(".pdf") and contents.startswith(b"%PDF-")
        valid_docx = safe_name.lower().endswith(".docx") and content_type == DOCX_MIME and is_valid_docx(contents)
        if not (valid_pdf or valid_docx):
            raise HTTPException(status_code=415, detail=f"{safe_name} must be a valid PDF or DOCX matching its file content.")
        extraction = await run_in_threadpool(extract_document, contents, "application/pdf" if valid_pdf else DOCX_MIME)
        validated.append((file, safe_name, contents, extraction))
    if set(details) != {Path(item[0].filename or "").name for item in validated}:
        raise HTTPException(status_code=422, detail="One or more historical document details have no matching file.")

    case = CaseRecord(
        reference=None,
        source=data.source,
        submitter_type=data.submitter_type,
        submitter_name=data.submitter_name,
        requesting_party_name=data.requesting_party_name,
        requesting_officer=data.requesting_officer,
        requesting_officer_position=data.requesting_officer_position,
        request_type=data.request_type,
        title=data.title,
        description=data.description,
        background_facts=data.description,
        legal_question=data.legal_question,
        received_date=data.received_date,
        received_channel=data.received_channel,
        financial_year=data.financial_year,
        tax_type=data.tax_type,
        tax_topic=data.tax_topic,
        tax_related=data.tax_related,
        status="COMPLETED",
        workflow_stage="HISTORICAL",
        record_origin="HISTORICAL",
        historical_status=data.historical_status,
        historical_source_key=data.source_key,
        historical_evidence=data.historical_evidence,
        registrar_id=current_user.id,
        imported_by_id=current_user.id,
        legal_sources=[],
        attachments=[],
        activities=[],
        correspondence=[],
    )
    written_paths: list[Path] = []
    settings.case_upload_dir.mkdir(parents=True, exist_ok=True)
    try:
        db.add(case)
        await db.flush()
        for item in data.legal_sources:
            db.add(CaseLegalSource(case_id=case.id, law_or_regulation=item.law_or_regulation, article=item.article, description=item.description, reference_type="LEGISLATION", manually_added=True, additional_notes="Historical citation transcribed from source materials; not verified against the central Legal Library."))
        for file, safe_name, contents, extraction in validated:
            storage_key = uuid.uuid4().hex
            path = settings.case_upload_dir / storage_key
            path.write_bytes(contents)
            written_paths.append(path)
            document = details[file.filename or ""]
            case.attachments.append(CaseAttachment(
                original_filename=safe_name,
                storage_key=storage_key,
                content_type="application/pdf" if safe_name.lower().endswith(".pdf") else DOCX_MIME,
                size_bytes=len(contents),
                description=document.description or None,
                document_category=document.category,
                document_date=document.document_date,
                source_party=data.submitter_name or data.requesting_party_name,
                version_number=1,
                uploaded_by_id=current_user.id,
                extraction_status=extraction.status,
                extracted_text=extraction.text,
                extraction_method=extraction.method,
                extraction_error=extraction.error,
                extraction_attempted_at=datetime.now(timezone.utc),
            ))
        case.activities.append(CaseActivity(actor_id=current_user.id, event_type="HISTORICAL_CASE_IMPORTED", details={"source_key": data.source_key, "historical_status": data.historical_status, "documents": [item[1] for item in validated], "current_workflow_approvals_created": False}))
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        for path in written_paths:
            path.unlink(missing_ok=True)
        raise HTTPException(status_code=409, detail="This historical case or one of its documents conflicts with an existing record.") from exc
    except Exception:
        await db.rollback()
        for path in written_paths:
            path.unlink(missing_ok=True)
        raise
    return await get_case(db, case.id)


@router.get("", response_model=list[CaseResponse])
async def list_cases(q: str | None = Query(default=None, max_length=120), source: str | None = Query(default=None, pattern="^(EXTERNAL|INTERNAL)$"), state: str | None = Query(default=None, pattern="^(DRAFT|REGISTERED|ASSIGNED|UNDER_REVIEW|RETURNED_FOR_CORRECTION|COMPLETED)$"), status: str | None = Query(default=None, pattern="^(DRAFT|REGISTERED|ASSIGNED|UNDER_REVIEW|RETURNED_FOR_CORRECTION|COMPLETED)$"), scope_filter: str | None = Query(default=None, alias="scope", pattern="^(assigned|review|registered)$"), current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if current_user.role != "ADMIN":
        require_case_role(current_user)
    scope = or_(CaseRecord.registrar_id == current_user.id, CaseRecord.assigned_officer_id == current_user.id, CaseRecord.supervisor_id == current_user.id)
    if current_user.role != "ADMIN":
        scope = or_(scope, CaseRecord.record_origin == "HISTORICAL")
    if current_user.role in {DIRECTOR, COMMISSIONER, COMMISSIONER_GENERAL}:
        scope = or_(scope, CaseRecord.workflow_stage == current_user.role)
    is_admin = current_user.role == "ADMIN"
    assigned_user = aliased(User)
    query = select(
        CaseRecord,
        User.full_name.label("registrar_name"),
        assigned_user.full_name.label("assigned_officer_name"),
    ).join(User, User.id == CaseRecord.registrar_id).outerjoin(
        assigned_user, assigned_user.id == CaseRecord.assigned_officer_id
    )
    if not is_admin:
        query = query.where(scope)
    if scope_filter == "assigned":
        query = query.where(CaseRecord.assigned_officer_id == current_user.id)
    elif scope_filter == "review":
        query = query.where(CaseRecord.workflow_stage == current_user.role)
    elif scope_filter == "registered":
        query = query.where(CaseRecord.registrar_id == current_user.id)
    query = query.where(CaseRecord.status != "DELETED").order_by(CaseRecord.updated_at.desc()).limit(100)
    if source:
        query = query.where(CaseRecord.source == source)
    selected_status = status or state
    if selected_status:
        query = query.where(CaseRecord.status == selected_status)
    if q:
        needle = f"%{q.strip()}%"
        query = query.where(or_(CaseRecord.reference.ilike(needle), CaseRecord.title.ilike(needle), CaseRecord.legal_question.ilike(needle), CaseRecord.description.ilike(needle), CaseRecord.request_type.ilike(needle)))
    result = await db.execute(query)
    return [
        {
            **CaseResponse.model_validate(case).model_dump(),
            "registrar_name": registrar_name if is_admin else None,
            "assigned_officer_name": assigned_officer_name,
        }
        for case, registrar_name, assigned_officer_name in result.all()
    ]


@router.post("/related/search")
async def search_related_cases(data: RelatedCaseQuery, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Retrieve authorized historical material, then rank with the Q/F/L/T/D/C/X formula."""
    if current_user.role != "ADMIN":
        require_case_role(current_user)
    if data.case_id:
        source_result = await db.execute(select(CaseRecord).options(selectinload(CaseRecord.legal_sources), selectinload(CaseRecord.attachments), selectinload(CaseRecord.reviews)).where(CaseRecord.id == data.case_id))
        source_case = source_result.scalar_one_or_none()
        if source_case is None:
            raise HTTPException(status_code=404, detail="Case not found")
        require_access(source_case, current_user)
        source_document_text = _text_document_content(source_case.attachments)
        data = data.model_copy(update={
            "title": source_case.title,
            "description": source_case.background_facts or source_case.description,
            "legal_question": source_case.legal_question,
            "additional_legal_questions": source_case.additional_legal_questions or [],
            "previous_actions": source_case.previous_actions or "",
            "tax_topic": source_case.tax_topic or "",
            "tax_periods": source_case.tax_periods or ([source_case.tax_period] if source_case.tax_period else []),
            "request_type_code": source_case.request_type_code,
            "legal_work_category_code": source_case.legal_work_category_code,
            "tax_type_codes": source_case.tax_type_codes or [],
            "legal_citations": [f"{item.law_or_regulation} {item.article or ''}".strip() for item in source_case.legal_sources],
            "document_terms": [source_document_text] if source_document_text else [],
        })
    signed_precedent = exists(
        select(CaseReview.id).where(
            CaseReview.case_id == CaseRecord.id,
            CaseReview.stage == "COMMISSIONER_GENERAL",
            CaseReview.action == "SIGN",
        )
    )
    query = (
        select(CaseRecord)
        .options(
            selectinload(CaseRecord.legal_sources),
            selectinload(CaseRecord.attachments),
            selectinload(CaseRecord.reviews),
        )
        .where(
            CaseRecord.record_origin == "WORKFLOW",
            CaseRecord.status == "COMPLETED",
            signed_precedent,
        )
    )
    if current_user.role != "ADMIN":
        visible_scope = or_(CaseRecord.registrar_id == current_user.id, CaseRecord.assigned_officer_id == current_user.id, CaseRecord.supervisor_id == current_user.id)
        visible_scope = or_(visible_scope, CaseRecord.record_origin == "HISTORICAL")
        if current_user.role in {DIRECTOR, COMMISSIONER, COMMISSIONER_GENERAL}:
            visible_scope = or_(visible_scope, CaseRecord.workflow_stage == current_user.role)
        query = query.where(visible_scope)
    if data.case_id:
        query = query.where(CaseRecord.id != data.case_id)
    search_text = " ".join([data.title, data.description, data.legal_question, *data.additional_legal_questions, data.previous_actions, data.tax_topic, *data.legal_citations, *data.document_terms]).strip()[:12000]
    if search_text:
        if db.bind is not None and db.bind.dialect.name == "postgresql":
            empty = literal_column("''")
            separator = literal_column("' '")
            text_columns = (
                CaseRecord.title, CaseRecord.description, CaseRecord.background_facts,
                CaseRecord.legal_question, CaseRecord.previous_actions, CaseRecord.tax_context,
                CaseRecord.tax_topic,
            )
            document_text = func.coalesce(text_columns[0], empty)
            for column in text_columns[1:]:
                document_text = document_text + separator + func.coalesce(column, empty)
            document = func.to_tsvector(literal_column("'simple'"), document_text)
            text_match = document.op("@@")(func.plainto_tsquery("simple", search_text))
            attachment_match = select(CaseAttachment.case_id).where(
                CaseAttachment.extraction_status == "COMPLETED",
                CaseAttachment.extracted_text.is_not(None),
                func.to_tsvector(literal_column("'simple'"), func.coalesce(CaseAttachment.extracted_text, empty)).op("@@")(func.plainto_tsquery("simple", search_text)),
            )
            retrieval = [or_(text_match, CaseRecord.id.in_(attachment_match))]
        else:
            terms = list(_tokens(search_text))[:12]
            attachment_match = exists(select(CaseAttachment.id).where(CaseAttachment.case_id == CaseRecord.id, CaseAttachment.extraction_status == "COMPLETED", or_(*(CaseAttachment.extracted_text.ilike(f"%{term}%") for term in terms)))) if terms else False
            retrieval = [or_(CaseRecord.title.ilike(f"%{term}%"), CaseRecord.description.ilike(f"%{term}%"), CaseRecord.background_facts.ilike(f"%{term}%"), CaseRecord.legal_question.ilike(f"%{term}%"), CaseRecord.previous_actions.ilike(f"%{term}%")) for term in terms]
            if terms:
                retrieval.append(attachment_match)
        if data.request_type_code:
            retrieval.append(CaseRecord.request_type_code == data.request_type_code)
        if data.legal_work_category_code:
            retrieval.append(CaseRecord.legal_work_category_code == data.legal_work_category_code)
        if data.tax_topic:
            retrieval.append(CaseRecord.tax_topic.ilike(f"%{data.tax_topic[:80]}%"))
        query = query.where(or_(*retrieval))
    cases = (await db.execute(query.order_by(CaseRecord.updated_at.desc(), CaseRecord.id).limit(500))).scalars().unique().all()
    linked_case_ids: set[uuid.UUID] = set()
    if data.case_id:
        linked_case_ids = set((await db.scalars(select(CaseRelatedLink.related_case_id).where(CaseRelatedLink.case_id == data.case_id))).all())
    ranked = []
    for candidate in cases:
        score, matched = _related_score(data, candidate, _text_document_content(candidate.attachments))
        if score > 0:
            approved = candidate.record_origin == "WORKFLOW" and candidate.status == "COMPLETED" and any(review.stage == "COMMISSIONER_GENERAL" and review.action == "SIGN" for review in candidate.reviews)
            related_source = [{"law_or_regulation": item.law_or_regulation, "article": item.article} for item in candidate.legal_sources]
            linked = candidate.id in linked_case_ids
            if candidate.record_origin == "HISTORICAL":
                material_type = "Historical case · response recorded" if candidate.historical_status == "RESPONSE_RECORDED" else "Historical case · verification required"
            else:
                material_type = "Approved Legal Opinion" if approved else "Unapproved working draft" if candidate.status == "DRAFT" else "Registered case in progress"
            ranked.append({"case_id": str(candidate.id), "reference": candidate.reference, "title": candidate.title, "request_type": candidate.request_type, "status": candidate.status, "workflow_stage": candidate.workflow_stage, "record_origin": candidate.record_origin, "historical_status": candidate.historical_status, "material_type": material_type, "approved_opinion": approved, "score": round(score, 2), "matched_on": matched, "legal_sources": related_source, "linked": linked})
    ranked.sort(key=lambda item: (-item["score"], item["reference"] or "", item["case_id"]))
    library_rows = []
    if search_text:
        empty = literal_column("''")
        separator = literal_column("' '")
        library_query = select(LibraryArticle, LibraryDocument).join(LibraryDocument, LibraryDocument.id == LibraryArticle.document_id).where(
            LibraryDocument.import_status == "PUBLISHED",
            LibraryDocument.is_archived.is_(False),
            LibraryArticle.verification_status == "VERIFIED",
            LibraryArticle.is_archived.is_(False),
        )
        if db.bind is not None and db.bind.dialect.name == "postgresql":
            article_text = func.coalesce(LibraryArticle.article_number, empty) + separator + func.coalesce(LibraryArticle.heading, empty) + separator + func.coalesce(LibraryArticle.text, empty) + separator + func.coalesce(LibraryArticle.chapter_or_section, empty) + separator + func.coalesce(LibraryDocument.title, empty) + separator + func.coalesce(LibraryDocument.instrument_number, empty)
            library_query = library_query.where(func.to_tsvector(literal_column("'simple'"), article_text).op("@@")(func.plainto_tsquery("simple", search_text)))
        else:
            terms = list(_tokens(search_text))[:12]
            if terms:
                library_query = library_query.where(or_(*(LibraryArticle.text.ilike(f"%{term}%") | LibraryArticle.heading.ilike(f"%{term}%") | LibraryArticle.article_number.ilike(f"%{term}%") | LibraryDocument.title.ilike(f"%{term}%") | LibraryDocument.instrument_number.ilike(f"%{term}%") for term in terms)))
        for article, document in (await db.execute(library_query.limit(100))).all():
            evidence = " ".join(filter(None, [document.title, document.instrument_number, article.article_number, article.heading, article.chapter_or_section, article.text]))
            score = _text_similarity(search_text, evidence) * 100
            if score <= 0:
                continue
            library_rows.append({"document_id": str(document.id), "article_id": str(article.id), "document_title": document.title, "instrument_number": document.instrument_number, "article_number": article.article_number, "heading": article.heading, "excerpt": article.text[:700], "language": article.language or document.language, "legal_status": document.legal_status, "source_url": document.source_url, "score": round(score, 2)})
        library_rows.sort(key=lambda item: (-item["score"], item["document_title"], item["article_number"]))
    return {"ranking_method": "Results use words from the current case and are limited to records you can access. Similarity is a research aid, not a legal conclusion. Legal materials are shown separately and include only published documents with verified article text.", "results": ranked[:10], "legal_materials": library_rows[:10]}


@router.get("/drafts")
async def list_legal_officer_drafts(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """One inbox for unfinished registrations, opinions, and returned work."""
    if current_user.role != ASSIGNED_STAFF:
        raise HTTPException(status_code=403, detail="The Drafts area is for Legal Officers")
    scope = or_(
        (CaseRecord.registrar_id == current_user.id) & (CaseRecord.status == "DRAFT"),
        (CaseRecord.assigned_officer_id == current_user.id) & (CaseRecord.status.in_(["ASSIGNED", "RETURNED_FOR_CORRECTION"])) & (CaseRecord.workflow_stage == "ASSIGNED_STAFF"),
    )
    records = (await db.execute(select(CaseRecord).options(selectinload(CaseRecord.opinion_versions)).where(scope).order_by(CaseRecord.updated_at.desc()).limit(200))).scalars().unique().all()
    items = []
    for case in records:
        if case.status == "DRAFT":
            kind, label, href = "REGISTRATION", "Incomplete registration", f"/cases/{case.id}/edit"
        elif case.status == "RETURNED_FOR_CORRECTION":
            kind, label, href = "RETURNED", "Returned for correction", f"/cases/{case.id}"
        else:
            kind, label, href = "LEGAL_OPINION", "Legal Opinion in progress", f"/cases/{case.id}"
        items.append({"id": str(case.id), "reference": case.reference, "title": case.title, "status": case.status, "workflow_stage": case.workflow_stage, "registration_step": case.registration_step, "updated_at": case.updated_at, "draft_type": kind, "draft_label": label, "has_saved_opinion": bool(case.opinion_versions), "href": href})
    return items


@router.post("/{case_id}/related/{related_case_id}", status_code=201)
async def link_related_case(case_id: uuid.UUID, related_case_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    require_access(case, current_user)
    if current_user.role != ASSIGNED_STAFF or case.assigned_officer_id != current_user.id or case.status in {"DRAFT", "COMPLETED"}:
        raise HTTPException(status_code=403, detail="Only the assigned Legal Officer may link research to an active case")
    related = await get_case(db, related_case_id)
    require_access(related, current_user)
    if related.id == case.id:
        raise HTTPException(status_code=422, detail="A case cannot be linked to itself")
    link = CaseRelatedLink(case_id=case.id, related_case_id=related.id, added_by_id=current_user.id)
    db.add(link)
    case.activities.append(CaseActivity(actor_id=current_user.id, event_type="RELATED_CASE_LINKED", details={"related_case_id": str(related.id), "related_reference": related.reference}))
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="These cases are already linked") from None
    return {"case_id": str(case.id), "related_case_id": str(related.id), "created_at": link.created_at}


@router.delete("/{case_id}/related/{related_case_id}", status_code=204)
async def unlink_related_case(case_id: uuid.UUID, related_case_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    require_access(case, current_user)
    if current_user.role != ASSIGNED_STAFF or case.assigned_officer_id != current_user.id or case.status in {"DRAFT", "COMPLETED"}:
        raise HTTPException(status_code=403, detail="Only the assigned Legal Officer may remove a research link from an active case")
    result = await db.execute(select(CaseRelatedLink).where(CaseRelatedLink.case_id == case.id, CaseRelatedLink.related_case_id == related_case_id))
    link = result.scalar_one_or_none()
    if link is None:
        raise HTTPException(status_code=404, detail="Related case link not found")
    await db.delete(link)
    case.activities.append(CaseActivity(actor_id=current_user.id, event_type="RELATED_CASE_UNLINKED", details={"related_case_id": str(related_case_id)}))
    await db.commit()


@router.get("/{case_id}", response_model=CaseResponse)
async def read_case(case_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    require_access(case, current_user)
    return case


@router.delete("/{case_id}", status_code=204)
async def archive_case(case_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Hide a case from active work lists while preserving its audit history and documents."""
    case = await get_case(db, case_id)
    is_admin = current_user.role == "ADMIN"
    is_own_draft = case.status == "DRAFT" and case.registrar_id == current_user.id
    if not (is_admin or is_own_draft):
        raise HTTPException(status_code=403, detail="Only an administrator may archive a registered case; Legal Officers may archive their own drafts")
    previous_status = case.status
    case.status = "DELETED"
    case.updated_at = datetime.now(timezone.utc)
    case.activities.append(CaseActivity(
        actor_id=current_user.id,
        event_type="CASE_ARCHIVED",
        details={"previous_status": previous_status},
        created_at=datetime.now(timezone.utc),
    ))
    await db.commit()


@admin_cases_router.delete("/{case_id}", status_code=204)
async def permanently_delete_case(case_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Only administrators may permanently delete cases")

    result = await db.execute(
        select(CaseRecord)
        .options(
            selectinload(CaseRecord.legal_sources),
            selectinload(CaseRecord.attachments),
            selectinload(CaseRecord.document_links),
            selectinload(CaseRecord.affected_parties),
            selectinload(CaseRecord.correspondence),
            selectinload(CaseRecord.activities),
            selectinload(CaseRecord.opinion_versions),
            selectinload(CaseRecord.reviews),
            selectinload(CaseRecord.related_case_links),
        )
        .where(CaseRecord.id == case_id)
    )
    case = result.scalar_one_or_none()
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")

    file_paths = [private_document_path(attachment.storage_key) for attachment in case.attachments]
    continuation_ids = (
        await db.execute(
            select(CaseRecord.id).where(CaseRecord.continuation_of_case_id == case.id)
        )
    ).scalars().all()
    now = datetime.now(timezone.utc)
    write_audit(
        db,
        actor=current_user,
        action_type="CASE_DELETED_BY_ADMIN",
        entity_type="Case",
        entity_id=case.id,
        entity_reference=case.reference or "Draft without reference",
        details={
            "case_id": str(case.id),
            "case_reference": case.reference,
            "continuation_links_cleared": len(continuation_ids),
        },
    )
    await db.flush()

    if continuation_ids:
        await db.execute(
            update(CaseRecord)
            .where(CaseRecord.id.in_(continuation_ids))
            .values(
                continuation_of_case_id=None,
                updated_at=now,
                version=CaseRecord.version + 1,
            )
        )

    case.reviews.clear()
    await db.flush()

    related_links = (
        await db.execute(
            select(CaseRelatedLink).where(
                or_(
                    CaseRelatedLink.case_id == case.id,
                    CaseRelatedLink.related_case_id == case.id,
                )
            )
        )
    ).scalars().all()
    for related_link in related_links:
        await db.delete(related_link)

    await db.delete(case)
    await db.commit()

    try:
        for path in file_paths:
            await run_in_threadpool(path.unlink, missing_ok=True)
    except OSError as exc:
        logger.exception("Case %s was deleted but attachment cleanup failed", case.id)
        raise HTTPException(
            status_code=500,
            detail="The case was deleted, but one or more stored documents could not be removed.",
        ) from exc


@router.post("/{case_id}/legal-sources", response_model=LegalSourceResponse, status_code=201)
async def add_verified_legal_source(case_id: uuid.UUID, data: LegalSourceInput, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    require_access(case, current_user)
    if current_user.role not in CASE_ROLES or current_user.id not in {case.assigned_officer_id, case.supervisor_id} or case.status == "DRAFT":
        raise HTTPException(status_code=403, detail="Only the assigned legal officer or supervisor may add a verified legal source")
    payload = data.model_dump()
    article = None
    document = None
    if data.library_article_id:
        article = await db.get(LibraryArticle, data.library_article_id)
        if article is None or article.document_id != data.library_document_id or article.is_archived or article.verification_status != "VERIFIED":
            raise HTTPException(status_code=422, detail="Choose a verified, active article from the selected Legal Library document")
    if data.library_document_id:
        document = await db.get(LibraryDocument, data.library_document_id)
        if document is None or document.is_archived or document.import_status != "PUBLISHED":
            raise HTTPException(status_code=422, detail="Choose an active published Legal Library document")
    if data.manually_added and (data.library_document_id or data.library_article_id):
        raise HTTPException(status_code=422, detail="A manual source cannot reference a central library record")
    payload["manually_added"] = not bool(document)
    source = CaseLegalSource(**payload, verified_by_id=current_user.id if document else None, verified_at=datetime.now(timezone.utc) if document else None)
    case.legal_sources.append(source)
    await db.commit()
    await db.refresh(source)
    return source


@router.get("/{case_id}/opinion", response_model=list[LegalOpinionResponse])
async def list_opinion_versions(case_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    require_access(case, current_user)
    return list(case.opinion_versions)


@router.put("/{case_id}/opinion", response_model=LegalOpinionResponse)
async def save_opinion_version(case_id: uuid.UUID, data: LegalOpinionInput, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    require_access(case, current_user)
    if current_user.role != ASSIGNED_STAFF or current_user.id != case.assigned_officer_id:
        raise HTTPException(status_code=403, detail="Only the assigned Legal Officer may prepare this Legal Opinion")
    if case.workflow_stage != "ASSIGNED_STAFF" or case.status not in {"ASSIGNED", "RETURNED_FOR_CORRECTION"}:
        raise HTTPException(status_code=409, detail="The case is not currently assigned for Legal Officer work")
    latest = max((version.version_number for version in case.opinion_versions), default=0)
    sections = {
        "legal_framework": data.legal_framework.strip(),
        "legal_analysis": data.legal_analysis.strip(),
        "conclusion": data.conclusion.strip(),
        "recommendations": data.recommendations.strip(),
    }
    if data.body and not any(sections.values()):
        # Keep legacy clients' complete text readable without treating it as
        # a separately written conclusion during submission.
        sections["legal_analysis"] = data.body.strip()
    body = "\n\n".join(
        f"{title}\n{text}"
        for key, title in (
            ("legal_framework", "1. Applicable Legal Framework"),
            ("legal_analysis", "2. Legal Analysis"),
            ("conclusion", "3. Legal Conclusion and Answer"),
            ("recommendations", "4. Recommendations"),
        )
        if (text := sections[key])
    )
    version = LegalOpinionVersion(case_id=case.id, version_number=latest + 1, body=body, sections=sections, created_by_id=current_user.id)
    db.add(version)
    case.updated_at = datetime.now(timezone.utc)
    case.activities.append(CaseActivity(actor_id=current_user.id, event_type="OPINION_VERSION_SAVED", details={"version_number": version.version_number}))
    await db.commit()
    await db.refresh(version)
    return version


@router.post("/{case_id}/opinion/submit", response_model=CaseResponse)
async def submit_opinion(case_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    require_access(case, current_user)
    if current_user.role != ASSIGNED_STAFF or current_user.id != case.assigned_officer_id:
        raise HTTPException(status_code=403, detail="Only the assigned Legal Officer may submit this Legal Opinion")
    if case.workflow_stage != "ASSIGNED_STAFF" or case.status not in {"ASSIGNED", "RETURNED_FOR_CORRECTION"}:
        raise HTTPException(status_code=409, detail="This case is not ready for Legal Officer submission")
    latest = max(case.opinion_versions, key=lambda version: version.version_number, default=None)
    if latest is None or not (latest.sections or {}).get("conclusion", "").strip():
        raise HTTPException(status_code=422, detail="Write and save the Legal Conclusion and Answer before submitting this Legal Opinion")
    # The Legal Officer's submission is the first recorded stage of the
    # five-stage approval trail, distinct from later approval decisions.
    db.add(CaseReview(case_id=case.id, stage="ASSIGNED_STAFF", action="SUBMIT", actor_id=current_user.id, opinion_version_id=latest.id, created_at=datetime.now(timezone.utc)))
    case.workflow_stage = "SUPERVISOR"
    case.status = "UNDER_REVIEW"
    case.updated_at = datetime.now(timezone.utc)
    case.activities.append(CaseActivity(actor_id=current_user.id, event_type="OPINION_SUBMITTED", details={"version_number": latest.version_number, "next_stage": "SUPERVISOR"}))
    await db.commit()
    return await get_case(db, case.id)


@router.get("/{case_id}/reviews", response_model=list[CaseReviewResponse])
async def list_case_reviews(case_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    require_access(case, current_user)
    result = await db.execute(select(CaseReview).where(CaseReview.case_id == case.id).order_by(CaseReview.created_at, CaseReview.id))
    return list(result.scalars().all())


def signed_opinion_html(case: CaseRecord, version: LegalOpinionVersion, signer: User, signature: UserSignature, signature_bytes: bytes, signed_at: datetime) -> bytes:
    mime = "image/png" if signature.content_type == "image/png" else "image/jpeg"
    encoded_signature = base64.b64encode(signature_bytes).decode("ascii")
    recipient = case.submitter_name or case.requesting_party_name or case.requesting_officer or "Recipient not recorded"
    reference_list = "<ul>" + "".join(
        f"<li>{html.escape(source.law_or_regulation)}{f' — {html.escape(source.article)}' if source.article else ''}</li>"
        for source in case.legal_sources
    ) + "</ul>" if case.legal_sources else "<p>No legal source was recorded on this case.</p>"
    attachment_list = "<ul>" + "".join(f"<li>{html.escape(item.original_filename)}</li>" for item in case.attachments) + "</ul>" if case.attachments else "<p>No supporting documents were recorded.</p>"
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Signed Legal Opinion - {html.escape(case.title)}</title><style>body{{font:16px/1.6 Georgia,serif;color:#17191c;max-width:850px;margin:48px auto;padding:0 28px}}h1{{font-size:30px;font-weight:400}}.meta{{color:#626b70;font:13px/1.5 Arial,sans-serif}}.opinion{{white-space:pre-wrap;border-top:1px solid #ddd;margin-top:28px;padding-top:24px}}.signature{{margin-top:36px}}.signature img{{display:block;max-width:240px;max-height:100px;object-fit:contain;object-position:left center}}.attachments{{font:13px/1.5 Arial,sans-serif;border-top:1px solid #ddd;padding-top:15px;margin-top:36px}}</style></head><body><p class="meta">REPUBLIC OF RWANDA · RWANDA REVENUE AUTHORITY<br>UMURAGE · Signed Legal Opinion</p><p class="meta">Case reference: {html.escape(case.reference or 'Not recorded')}<br>Recipient: {html.escape(recipient)}<br>Document version: {version.version_number}</p><h1>{html.escape(case.title)}</h1><p><strong>Subject: {html.escape(case.title)}</strong></p><h2>Legal Opinion</h2><div class="opinion">{html.escape(version.body)}</div><h2>Recorded legal sources</h2>{reference_list}<div class="signature"><p>Signed electronically by <strong>{html.escape(signer.full_name)}</strong><br>Commissioner General<br>{signed_at.isoformat()}</p><img alt="Commissioner General signature" src="data:{mime};base64,{encoded_signature}"></div><section class="attachments"><h2>Case documents</h2><p>Original case documents remain separately downloadable from UMURAGE.</p>{attachment_list}</section></body></html>"""
    return page.encode("utf-8")


@router.post("/{case_id}/approval-action", response_model=CaseResponse)
async def record_approval_action(case_id: uuid.UUID, data: ApprovalActionInput, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    require_access(case, current_user)
    stage = case.workflow_stage
    if stage not in APPROVAL_STAGES[1:]:
        raise HTTPException(status_code=409, detail="This case is not waiting for an approval-stage action")
    if current_user.role != stage or (stage == "SUPERVISOR" and current_user.id != case.supervisor_id):
        raise HTTPException(status_code=403, detail="This case is assigned to a different reviewer")
    latest = max(case.opinion_versions, key=lambda version: version.version_number, default=None)
    if latest is None:
        raise HTTPException(status_code=409, detail="The Legal Opinion version is unavailable")
    signed_attachment: CaseAttachment | None = None
    signature_version: int | None = None
    document_hash: str | None = None
    if data.action == "RETURN_FOR_CORRECTION":
        if stage == "COMMISSIONER_GENERAL":
            raise HTTPException(status_code=422, detail="The Commissioner General must provide the final signature")
        case.workflow_stage = "ASSIGNED_STAFF"
        case.status = "RETURNED_FOR_CORRECTION"
    elif stage == "COMMISSIONER_GENERAL":
        if data.action != "SIGN":
            raise HTTPException(status_code=422, detail="The Commissioner General must provide the final signature")
        signature = await db.get(UserSignature, current_user.id)
        if signature is None:
            raise HTTPException(status_code=409, detail="Save your signature before signing this document.")
        signature_file = settings.signature_upload_dir / signature.storage_key
        if not signature_file.is_file():
            raise HTTPException(status_code=409, detail="Your saved signature file is unavailable. Replace it before signing.")
        signed_at = datetime.now(timezone.utc)
        signed_bytes = signed_opinion_html(case, latest, current_user, signature, signature_file.read_bytes(), signed_at)
        document_hash = hashlib.sha256(signed_bytes).hexdigest()
        signature_version = signature.version
        storage_key = uuid.uuid4().hex
        settings.case_upload_dir.mkdir(parents=True, exist_ok=True)
        signed_path = settings.case_upload_dir / storage_key
        signed_path.write_bytes(signed_bytes)
        filename = SAFE_FILENAME.sub("_", case.title).strip(" ._")[:120] or "case"
        signed_attachment = CaseAttachment(
            case_id=case.id,
            original_filename=f"{filename}-signed-opinion-v{latest.version_number}.html",
            storage_key=storage_key,
            content_type="text/html; charset=utf-8",
            size_bytes=len(signed_bytes),
            description=f"Immutable signed Legal Opinion version {latest.version_number}; SHA-256 {document_hash}",
            document_category="SIGNED_LEGAL_OPINION",
            document_date=signed_at.date(),
            source_party=current_user.full_name,
            version_number=1,
            uploaded_by_id=current_user.id,
            extraction_status="COMPLETED",
            extracted_text=latest.body,
            extraction_method="signed_opinion_snapshot",
            extraction_attempted_at=signed_at,
        )
        case.attachments.append(signed_attachment)
        case.activities.append(CaseActivity(actor_id=current_user.id, event_type="SIGNED_DOCUMENT_CREATED", details={"opinion_version": latest.version_number, "signature_version": signature_version, "sha256": document_hash, "filename": signed_attachment.original_filename}, created_at=signed_at))
        case.workflow_stage = "COMPLETED"
        case.status = "COMPLETED"
    else:
        if data.action != "APPROVE":
            raise HTTPException(status_code=422, detail="Choose approve or return for correction at this review stage")
        next_stage = APPROVAL_STAGES[APPROVAL_STAGES.index(stage) + 1]
        case.workflow_stage = next_stage
        case.status = "UNDER_REVIEW"
    review = CaseReview(case_id=case.id, stage=stage, action=data.action, actor_id=current_user.id, opinion_version_id=latest.id, comment=(data.comment or "").strip() or None, signed_document_version=latest.version_number if data.action == "SIGN" else None, signed_document_hash=document_hash, signature_version=signature_version, signature_snapshot_key=signed_attachment.storage_key if signed_attachment else None, created_at=datetime.now(timezone.utc))
    db.add(review)
    case.updated_at = datetime.now(timezone.utc)
    case.activities.append(CaseActivity(actor_id=current_user.id, event_type=f"APPROVAL_{data.action}", details={"stage": stage, "opinion_version": latest.version_number, "comment": (data.comment or "").strip() or None, **({"signature_version": signature_version, "signed_document_hash": document_hash} if data.action == "SIGN" else {})}))
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        if signed_attachment is not None:
            (settings.case_upload_dir / signed_attachment.storage_key).unlink(missing_ok=True)
        raise
    return await get_case(db, case.id)


@router.patch("/{case_id}", response_model=CaseResponse)
async def update_case(case_id: uuid.UUID, data: CaseInput, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    require_access(case, current_user)
    if case.status != "DRAFT" or case.registrar_id != current_user.id:
        raise HTTPException(status_code=409, detail="Only the case registrar may edit a draft")
    if data.expected_version is None:
        raise HTTPException(status_code=428, detail="Draft updates require the version that was last read.")
    if data.expected_version != case.version:
        raise HTTPException(status_code=409, detail="This draft changed in another session. Reload it before saving to avoid replacing newer information.")
    await apply_data(db, case, data, current_user)
    from app.audit.service import write_audit
    write_audit(db, actor=current_user, action_type="CASE_DRAFT_UPDATED", entity_type="Case", entity_id=case.id, entity_reference=case.reference or case.title, details={"registration_step": data.registration_step})
    try:
        await db.commit()
    except StaleDataError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="This draft changed in another session. Reload it before saving to avoid replacing newer information.") from exc
    return await get_case(db, case.id)


@router.post("/{case_id}/submit", response_model=CaseResponse)
async def submit_case(case_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    if case.registrar_id != current_user.id:
        raise HTTPException(status_code=404, detail="Case not found")
    if case.status != "DRAFT":
        raise HTTPException(status_code=409, detail="Only drafts can be submitted")
    validate_for_submission(case)
    officer, supervisor = await validate_assignment_selection(db, case.assigned_officer_id, case.supervisor_id, current_user, require_both=True, allow_registrar_draft=True)
    assert officer is not None and supervisor is not None
    case.status = "ASSIGNED"
    case.workflow_stage = "ASSIGNED_STAFF"
    case.reference = f"UM-{datetime.now(timezone.utc):%Y%m%d}-{uuid.uuid4().hex[:8].upper()}"
    case.submitted_at = datetime.now(timezone.utc)
    case.activities.append(CaseActivity(
        actor_id=current_user.id,
        event_type="CASE_REGISTERED",
        details={"assigned_officer_id": str(officer.id), "assigned_officer_name": officer.full_name, "supervisor_id": str(supervisor.id), "supervisor_name": supervisor.full_name},
    ))
    await db.commit()
    return await get_case(db, case.id)


@router.post("/{case_id}/assignment", response_model=CaseResponse)
async def assign_case(case_id: uuid.UUID, data: AssignmentInput, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    if current_user.role not in ASSIGNMENT_ROLES:
        raise HTTPException(status_code=403, detail="Assignment permission required")
    # Authorized assignment roles may claim a newly submitted case into their
    # supervised scope; other staff still need explicit case participation.
    if not can_access(case, current_user) and case.status == "DRAFT":
        raise HTTPException(status_code=404, detail="Case not found")
    officer = await db.get(User, data.assigned_officer_id)
    supervisor = await db.get(User, data.supervisor_id)
    if not officer or not officer.is_active or officer.role != ASSIGNED_STAFF:
        raise HTTPException(status_code=422, detail="Assigned Legal Officer must be an active assigned-staff employee")
    if not supervisor or not supervisor.is_active or supervisor.role != SUPERVISOR:
        raise HTTPException(status_code=422, detail="Supervisor must be an active supervisor")
    if officer.id == supervisor.id:
        raise HTTPException(status_code=422, detail="Assigned Legal Officer and Supervisor must be different employees")
    if case.status == "DRAFT":
        raise HTTPException(status_code=409, detail="Submit the case before recording assignment")
    case.assigned_officer_id = officer.id
    case.supervisor_id = supervisor.id
    # Assignment changes are logged separately and do not advance or reset the
    # current workflow stage or case status.
    case.activities.append(CaseActivity(actor_id=current_user.id, event_type="ASSIGNMENT_UPDATED", details={"assigned_officer_id": str(officer.id), "assigned_officer_name": officer.full_name, "supervisor_id": str(supervisor.id), "supervisor_name": supervisor.full_name}))
    await db.commit()
    return await get_case(db, case.id)


@router.post("/{case_id}/documents", response_model=CaseResponse, status_code=201)
async def upload_document(case_id: uuid.UUID, file: UploadFile = File(...), description: str = Form(default=""), document_category: str = Form(default="OTHER"), document_date: str | None = Form(default=None), source_party: str | None = Form(default=None), current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await _save_document_batch(case_id, [file], description, document_category, document_date, source_party, current_user, db)


@router.post("/{case_id}/documents/bulk", response_model=CaseResponse, status_code=201)
async def upload_documents(case_id: uuid.UUID, files: list[UploadFile] = File(...), description: str = Form(default=""), document_category: str = Form(default="OTHER"), document_date: str | None = Form(default=None), source_party: str | None = Form(default=None), current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await _save_document_batch(case_id, files, description, document_category, document_date, source_party, current_user, db)


async def _save_document_batch(case_id: uuid.UUID, files: list[UploadFile], description: str, document_category: str, document_date: str | None, source_party: str | None, current_user: User, db: AsyncSession):
    case = await get_case(db, case_id)
    require_access(case, current_user)
    if case.status != "DRAFT" or case.registrar_id != current_user.id:
        raise HTTPException(status_code=409, detail="Documents can only be added to your draft")
    if not files:
        raise HTTPException(status_code=422, detail="Choose at least one document to upload")
    if len(case.attachments) + len(files) > 20:
        raise HTTPException(status_code=413, detail="A case can have at most 20 supporting documents")
    valid_categories = {"REQUEST", "TAX_NOTICE", "COURT", "CONTRACT", "LEGISLATION", "CORRESPONDENCE", "EVIDENCE", "OTHER"}
    if document_category not in valid_categories:
        raise HTTPException(status_code=422, detail="Choose a valid document category")
    try:
        parsed_document_date = datetime.strptime(document_date, "%Y-%m-%d").date() if document_date else None
    except ValueError:
        raise HTTPException(status_code=422, detail="Enter a valid document date") from None
    validated = []
    for file in files:
        extension = ALLOWED_TYPES.get(file.content_type or "")
        if extension is None or Path(file.filename or "").suffix.lower() != extension:
            raise HTTPException(status_code=415, detail="Allowed document types: PDF, DOCX, JPEG, PNG, and plain text")
        contents = await file.read(settings.case_upload_max_bytes + 1)
        if not contents or len(contents) > settings.case_upload_max_bytes:
            raise HTTPException(status_code=413, detail="Each document must be between 1 byte and 10 MB")
        if not FILE_SIGNATURES[file.content_type](contents):
            raise HTTPException(status_code=415, detail="File contents do not match the selected document type")
        safe_name = SAFE_FILENAME.sub("_", Path(file.filename or "document").name)[:255]
        extraction = await run_in_threadpool(extract_document, contents, file.content_type)
        validated.append((file, safe_name, contents, extraction))

    names = {name for _, name, _, _ in validated}
    result = await db.execute(select(CaseAttachment.original_filename, func.max(CaseAttachment.version_number)).where(CaseAttachment.case_id == case.id, CaseAttachment.original_filename.in_(names)).group_by(CaseAttachment.original_filename))
    versions = {name: max_version for name, max_version in result.all()}
    written_paths: list[Path] = []
    settings.case_upload_dir.mkdir(parents=True, exist_ok=True)
    try:
        for file, safe_name, contents, extraction in validated:
            storage_key = uuid.uuid4().hex
            destination = settings.case_upload_dir / storage_key
            destination.write_bytes(contents)
            written_paths.append(destination)
            version = versions.get(safe_name, 0) + 1
            versions[safe_name] = version
            db.add(CaseAttachment(case_id=case.id, original_filename=safe_name, storage_key=storage_key, content_type=file.content_type or "application/octet-stream", size_bytes=len(contents), description=description[:1000] or None, document_category=document_category, document_date=parsed_document_date, source_party=(source_party or "").strip()[:240] or None, version_number=version, uploaded_by_id=current_user.id, extraction_status=extraction.status, extracted_text=extraction.text, extraction_method=extraction.method, extraction_error=extraction.error, extraction_attempted_at=datetime.now(timezone.utc)))
        case.activities.append(CaseActivity(actor_id=current_user.id, event_type="DOCUMENTS_UPLOADED", details={"count": str(len(validated)), "filenames": [name for _, name, _, _ in validated]}))
        await db.commit()
    except Exception:
        await db.rollback()
        for path in written_paths:
            path.unlink(missing_ok=True)
        raise
    return await get_case(db, case.id)


@router.post("/{case_id}/documents/{document_id}/extract", response_model=AttachmentResponse)
async def retry_document_extraction(case_id: uuid.UUID, document_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    require_access(case, current_user)
    can_retry = current_user.role == "ADMIN" or case.assigned_officer_id == current_user.id or (case.status == "DRAFT" and case.registrar_id == current_user.id)
    if not can_retry:
        raise HTTPException(status_code=403, detail="Only ADMIN or the Legal Officer responsible for this case may retry extraction")
    result = await db.execute(select(CaseAttachment).where(CaseAttachment.id == document_id, CaseAttachment.case_id == case.id))
    attachment = result.scalar_one_or_none()
    if attachment is None:
        raise HTTPException(status_code=404, detail="Document not found")
    path = private_document_path(attachment.storage_key)
    if not path.is_file() or path.stat().st_size > settings.case_upload_max_bytes:
        raise HTTPException(status_code=404, detail="Document file is unavailable")
    extraction = await run_in_threadpool(extract_document, path.read_bytes(), attachment.content_type)
    attachment.extraction_status = extraction.status
    attachment.extracted_text = extraction.text
    attachment.extraction_method = extraction.method
    attachment.extraction_error = extraction.error
    attachment.extraction_attempted_at = datetime.now(timezone.utc)
    case.activities.append(CaseActivity(actor_id=current_user.id, event_type="DOCUMENT_EXTRACTION_RETRIED", details={"document_id": str(attachment.id), "status": extraction.status}))
    await db.commit()
    return AttachmentResponse.model_validate(attachment)


@router.post("/{case_id}/document-links", response_model=CaseResponse, status_code=201)
async def add_document_link(case_id: uuid.UUID, data: CaseDocumentLinkInput, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    require_access(case, current_user)
    can_manage = current_user.role == "ADMIN" or (case.status == "DRAFT" and case.registrar_id == current_user.id) or (case.status != "DRAFT" and case.assigned_officer_id == current_user.id)
    if not can_manage:
        raise HTTPException(status_code=403, detail="Only the draft registrar, assigned Legal Officer or ADMIN may add a supporting link")
    if len(case.document_links) >= 20:
        raise HTTPException(status_code=413, detail="A case can have at most 20 supporting document links")
    from urllib.parse import urlsplit
    link_title = data.title or urlsplit(data.url).hostname or data.url
    link = CaseDocumentLink(case_id=case.id, title=link_title, url=data.url, description=data.description, added_by_id=current_user.id)
    db.add(link)
    case.activities.append(CaseActivity(actor_id=current_user.id, event_type="DOCUMENT_LINK_ADDED", details={"title": data.title, "url": data.url}))
    await db.commit()
    return await get_case(db, case.id)


@router.patch("/{case_id}/document-links/{link_id}", response_model=CaseResponse)
async def update_document_link(case_id: uuid.UUID, link_id: uuid.UUID, data: CaseDocumentLinkUpdate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    require_access(case, current_user)
    can_edit = (case.status == "DRAFT" and case.registrar_id == current_user.id) or current_user.role == "ADMIN" or (case.status != "DRAFT" and case.assigned_officer_id == current_user.id)
    if not can_edit:
        raise HTTPException(status_code=404, detail="Document link not found")
    link = await db.scalar(select(CaseDocumentLink).where(CaseDocumentLink.id == link_id, CaseDocumentLink.case_id == case.id))
    if link is None:
        raise HTTPException(status_code=404, detail="Document link not found")
    from urllib.parse import urlsplit
    old_domain = urlsplit(link.url).hostname
    link.url = data.url
    link.title = urlsplit(data.url).hostname or data.url
    link.description = None
    case.activities.append(CaseActivity(actor_id=current_user.id, event_type="DOCUMENT_LINK_UPDATED", details={"previous_domain": old_domain, "domain": link.title}))
    await db.commit()
    return await get_case(db, case.id)


@router.delete("/{case_id}/document-links/{link_id}", response_model=CaseResponse)
async def remove_document_link(case_id: uuid.UUID, link_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    require_access(case, current_user)
    can_edit = (case.status == "DRAFT" and case.registrar_id == current_user.id) or current_user.role == "ADMIN" or (case.status != "DRAFT" and case.assigned_officer_id == current_user.id)
    if not can_edit:
        raise HTTPException(status_code=404, detail="Document link not found")
    result = await db.execute(select(CaseDocumentLink).where(CaseDocumentLink.id == link_id, CaseDocumentLink.case_id == case.id))
    link = result.scalar_one_or_none()
    if link is None:
        raise HTTPException(status_code=404, detail="Document link not found")
    case.activities.append(CaseActivity(actor_id=current_user.id, event_type="DOCUMENT_LINK_REMOVED", details={"title": link.title}))
    await db.delete(link)
    await db.commit()
    return await get_case(db, case.id)


@router.get("/{case_id}/documents/{document_id}")
async def download_document(case_id: uuid.UUID, document_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    require_access(case, current_user)
    result = await db.execute(select(CaseAttachment).where(CaseAttachment.id == document_id, CaseAttachment.case_id == case.id))
    attachment = result.scalar_one_or_none()
    if attachment is None:
        raise HTTPException(status_code=404, detail="Document not found")
    path = private_document_path(attachment.storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Document file is unavailable")
    write_audit(db, actor=current_user, action_type="CASE_DOCUMENT_DOWNLOADED", entity_type="Case", entity_id=case.id, entity_reference=case.reference or case.title, details={"filename": attachment.original_filename})
    await db.commit()
    return FileResponse(path, media_type=attachment.content_type, filename=attachment.original_filename, headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


@router.delete("/{case_id}/documents/{document_id}", status_code=204)
async def delete_document(case_id: uuid.UUID, document_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    case = await get_case(db, case_id)
    if case.registrar_id != current_user.id or case.status != "DRAFT":
        raise HTTPException(status_code=404, detail="Document not found")
    result = await db.execute(select(CaseAttachment).where(CaseAttachment.id == document_id, CaseAttachment.case_id == case.id))
    attachment = result.scalar_one_or_none()
    if attachment is None:
        raise HTTPException(status_code=404, detail="Document not found")
    path = private_document_path(attachment.storage_key)
    await db.delete(attachment)
    await db.commit()
    path.unlink(missing_ok=True)
