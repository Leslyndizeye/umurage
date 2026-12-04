from __future__ import annotations

import hashlib
import io
import re
import uuid
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path, PurePosixPath

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import String, and_, func, not_, or_, select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.cases.document_extraction import extract_document
from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user
from app.legal_library.models import LibraryArticle, LibraryAuditEvent, LibraryDocument, LibraryImport, LibraryImportItem, LibraryRelation
from app.legal_library.schemas import LibraryArticleInput, LibraryArticleResponse, LibraryArticleUpdate, LibraryDocumentResponse, LibraryDocumentUpdate, LibraryImportResponse, LibraryRelatedDocumentResponse, LibraryRelationInput, LibrarySearchResult, LibrarySearchResponse
from app.users.models import User


router = APIRouter(prefix="/legal-library", tags=["legal library"])
ADMIN = "ADMIN"
LIBRARY_ROLES = {"ADMIN", "ASSIGNED_STAFF", "SUPERVISOR", "DIRECTOR", "COMMISSIONER", "COMMISSIONER_GENERAL"}
MAX_SINGLE_PDF_BYTES = 25 * 1024 * 1024
MAX_SINGLE_PDF_UPLOAD_BYTES = 300 * 1024 * 1024
MAX_ZIP_BYTES = 50 * 1024 * 1024
MAX_ZIP_EXPANDED_BYTES = 200 * 1024 * 1024
MAX_ZIP_ENTRIES = 250
MAX_ZIP_PDF_BYTES = 25 * 1024 * 1024
SAFE_FILENAME = re.compile(r"[^A-Za-z0-9._ -]")
ARTICLE_START = re.compile(r"^\s*Article\s+(One|First|[\d]+[A-Za-z]?(?:\([\d]+\))?)(?:\s*[.\-:]\s*(.*))?\s*$", re.IGNORECASE)
CONTENTS_MARKER = re.compile(r"\b(?:TABLE\s+OF\s+CONTENTS|TABLE\s+DES\s+MATI[EÈ]RES|ISHAKIRO)\b", re.IGNORECASE)
BODY_START_MARKER = re.compile(r"\b(?:ADOPTS|ENACTS|HEREBY\s+ORDERS|HEREBY\s+ADOPTS|DECIDES|ORDERS)\s*:", re.IGNORECASE)


def _require_admin(user: User) -> None:
    if user.role != ADMIN:
        raise HTTPException(status_code=403, detail="Legal Library administration permission required")


def _require_library_access(user: User) -> None:
    if user.role not in LIBRARY_ROLES:
        raise HTTPException(status_code=403, detail="Legal Library access permission required")


def _safe_storage_path(storage_key: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{32}", storage_key):
        raise HTTPException(status_code=404, detail="Library document is unavailable")
    root = settings.legal_library_upload_dir.resolve()
    path = (root / storage_key).resolve()
    if path.parent != root:
        raise HTTPException(status_code=404, detail="Library document is unavailable")
    return path


def _document_response(document: LibraryDocument, include_articles: bool = False, include_archived_articles: bool = False) -> LibraryDocumentResponse:
    return LibraryDocumentResponse(
        id=document.id,
        title=document.title,
        suggested_title=document.suggested_title,
        instrument_number=document.instrument_number,
        year=document.year,
        document_type=document.document_type,
        enacted_date=document.enacted_date,
        publication_date=document.publication_date,
        effective_date=document.effective_date,
        gazette_reference=document.gazette_reference,
        issuing_authority=document.issuing_authority,
        language=document.language,
        legal_domain=document.legal_domain,
        legal_status=document.legal_status,
        source_url=document.source_url,
        source_website=document.source_website,
        collection_category=document.collection_category,
        available_languages=document.available_languages,
        english_text_status=document.english_text_status,
        original_filename=document.original_filename,
        size_bytes=document.size_bytes,
        extraction_status=document.extraction_status,
        extraction_method=document.extraction_method,
        extraction_error=document.extraction_error,
        import_status=document.import_status,
        is_archived=document.is_archived,
        previous_version_id=document.previous_version_id,
        created_at=document.created_at,
        updated_at=document.updated_at,
        article_count=sum(not article.is_archived for article in document.articles),
        articles=[LibraryArticleResponse.model_validate(article) for article in document.articles if include_archived_articles or not article.is_archived] if include_articles else [],
    )


async def _load_document_response(db: AsyncSession, document_id: uuid.UUID) -> LibraryDocument:
    """Reload scalar fields and articles together after commits expire ORM state."""
    result = await db.execute(
        select(LibraryDocument)
        .where(LibraryDocument.id == document_id)
        .options(selectinload(LibraryDocument.articles))
        .execution_options(populate_existing=True)
    )
    return result.scalar_one()


def _article_suggestions(text: str) -> list[tuple[str, str | None, str]]:
    """Split body articles into review-only text blocks, excluding contents pages."""
    pages = text.split("\f")
    body_lines: list[str] = []
    inside_contents = False
    for page in pages:
        if CONTENTS_MARKER.search(page):
            inside_contents = True
        if inside_contents:
            body_start = BODY_START_MARKER.search(page)
            if body_start:
                page = page[body_start.start():]
                inside_contents = False
            else:
                continue
        body_lines.extend(page.splitlines())

    lines = body_lines
    starts: list[tuple[int, str, str | None]] = []
    for index, line in enumerate(lines):
        match = ARTICLE_START.match(line)
        if match:
            number = {"one": "1", "first": "1"}.get(match.group(1).casefold(), match.group(1))
            starts.append((index, number, (match.group(2) or "").strip() or None))
    suggested: list[tuple[str, str | None, str]] = []
    for offset, (start, number, heading) in enumerate(starts):
        end = starts[offset + 1][0] if offset + 1 < len(starts) else len(lines)
        body = "\n".join(lines[start:end]).strip()
        if body:
            suggested.append((number, heading, body))
    return suggested[:1000]


async def _record_pdf(
    db: AsyncSession,
    import_record: LibraryImport,
    filename: str,
    content: bytes,
    actor: User,
    previous_version_id: uuid.UUID | None = None,
) -> tuple[LibraryImportItem, LibraryDocument | None]:
    clean_name = SAFE_FILENAME.sub("_", PurePosixPath(filename.replace("\\", "/")).name)[:255] or "legal-document.pdf"
    if not clean_name.lower().endswith(".pdf") or not content.startswith(b"%PDF-"):
        item = LibraryImportItem(import_id=import_record.id, filename=clean_name, status="FAILED", message="File is not a valid PDF.")
        db.add(item)
        return item, None
    if len(content) > MAX_ZIP_PDF_BYTES:
        item = LibraryImportItem(import_id=import_record.id, filename=clean_name, status="FAILED", message="PDF exceeds the 25 MB per-document limit.")
        db.add(item)
        return item, None
    digest = hashlib.sha256(content).hexdigest()
    duplicate = await db.scalar(select(LibraryDocument).where(LibraryDocument.sha256 == digest).limit(1))
    if duplicate:
        item = LibraryImportItem(import_id=import_record.id, filename=clean_name, status="DUPLICATE", message="This file already exists in the Legal Library.", document_id=duplicate.id)
        db.add(item)
        return item, None
    extraction = await run_in_threadpool(extract_document, content, "application/pdf")
    storage_key = uuid.uuid4().hex
    destination_dir = settings.legal_library_upload_dir
    destination_dir.mkdir(parents=True, exist_ok=True)
    _safe_storage_path(storage_key).write_bytes(content)
    document = LibraryDocument(
        title="",
        original_filename=clean_name,
        storage_key=storage_key,
        content_type="application/pdf",
        size_bytes=len(content),
        sha256=digest,
        extracted_text=extraction.text,
        extraction_status=extraction.status,
        extraction_method=extraction.method,
        extraction_error=extraction.error,
        extraction_attempted_at=datetime.now(timezone.utc),
        import_status="PENDING_REVIEW",
        legal_status="UNKNOWN",
        previous_version_id=previous_version_id,
        created_by_id=actor.id,
        updated_by_id=actor.id,
    )
    db.add(document)
    await db.flush()
    for order, (number, heading, article_text) in enumerate(_article_suggestions(extraction.text or "")):
        db.add(LibraryArticle(document_id=document.id, article_number=number, heading=heading, text=article_text, verification_status="NEEDS_REVIEW", sort_order=order, created_by_id=actor.id, updated_by_id=actor.id))
    item = LibraryImportItem(import_id=import_record.id, filename=clean_name, status="PENDING_REVIEW", message="PDF saved. Review its metadata and extracted text before publishing.", document_id=document.id)
    db.add(item)
    db.add(LibraryAuditEvent(actor_id=actor.id, action="DOCUMENT_IMPORTED", record_type="DOCUMENT", record_id=document.id, details={"import_id": str(import_record.id), "filename": clean_name, "extraction_status": extraction.status}))
    return item, document


async def _finish_import(db: AsyncSession, record: LibraryImport, items: list[LibraryImportItem]) -> LibraryImportResponse:
    counts: dict[str, int] = {}
    for item in items:
        counts[item.status] = counts.get(item.status, 0) + 1
    record.summary = {
        "total_files": len(items),
        "documents_awaiting_review": counts.get("PENDING_REVIEW", 0),
        "duplicates": counts.get("DUPLICATE", 0),
        "failed_files": counts.get("FAILED", 0),
        "unsupported_files": counts.get("UNSUPPORTED", 0),
        "successfully_published": 0,
    }
    record.status = "COMPLETED" if not counts.get("FAILED") else "COMPLETED_WITH_ERRORS"
    await db.commit()
    result = await db.execute(select(LibraryImportItem).where(LibraryImportItem.import_id == record.id))
    return LibraryImportResponse(id=record.id, filename=record.filename, import_type=record.import_type, status=record.status, summary=record.summary, created_at=record.created_at or datetime.now(timezone.utc), items=list(result.scalars().all()))


@router.get("/search", response_model=LibrarySearchResponse)
async def search_library(
    q: str = Query(default="", max_length=240),
    document_type: str | None = Query(default=None, max_length=32),
    tax_domain: str | None = Query(default=None, max_length=48),
    applicability: str | None = Query(default=None, max_length=32),
    effective_tax_year: int | None = Query(default=None, ge=1800, le=2200),
    legal_status: str | None = Query(default=None, max_length=32),
    collection_category: str | None = Query(default=None, max_length=80),
    year: int | None = Query(default=None, ge=1800, le=2200),
    language: str | None = Query(default=None, max_length=32),
    published_after: date | None = None,
    published_before: date | None = None,
    effective_after: date | None = None,
    effective_before: date | None = None,
    published_only: bool = Query(default=False),
    limit: int = Query(default=200, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_library_access(current_user)
    # The staff library can search the full catalog, including documents that
    # still need metadata review. Those records remain visibly marked as
    # pending; case-source pickers request published_only so only approved
    # library records can be cited there.
    query = select(LibraryDocument).where(LibraryDocument.is_archived.is_(False))
    if published_only:
        query = query.where(LibraryDocument.import_status == "PUBLISHED")
    if document_type:
        type_value = document_type.upper()
        type_patterns = {
            "PRIMARY_AMENDING_LAWS": ("%law no%", "%law n°%", "%law nº%", "%law no.%"),
            "ORDERS": ("%ministerial order%", "%presidential order%", "%prime minister order%"),
            "CG_RULES_RULINGS_INSTRUCTIONS": ("%commissioner general%", "%public ruling%", "%service note%", "%cg instruction%"),
            "COURT_JUDGMENTS_GUIDES": ("%judgment%", "%rcom%", "%rcoma%", "%handbook%", "%guide%"),
        }
        if type_value in type_patterns:
            terms = type_patterns[type_value]
            title_match = or_(*(LibraryDocument.title.ilike(term) for term in terms))
            category_match = or_(*(LibraryDocument.collection_category.ilike(term) for term in terms))
            non_statute_signals = or_(
                LibraryDocument.title.ilike("%commissioner general%"),
                LibraryDocument.title.ilike("%instruction%"),
                LibraryDocument.title.ilike("%public ruling%"),
                LibraryDocument.title.ilike("%service note%"),
                LibraryDocument.title.ilike("%order%"),
                LibraryDocument.title.ilike("%judgment%"),
                LibraryDocument.title.ilike("%rcom%"),
            )
            native_types = {
                "PRIMARY_AMENDING_LAWS": ("LAW",),
                "ORDERS": ("ORDER", "DECREE", "REGULATION"),
                "CG_RULES_RULINGS_INSTRUCTIONS": (),
                "COURT_JUDGMENTS_GUIDES": ("JUDGMENT",),
            }[type_value]
            if type_value == "PRIMARY_AMENDING_LAWS":
                query = query.where(and_(or_(title_match, category_match, LibraryDocument.document_type.in_(native_types)), not_(non_statute_signals)))
            else:
                query = query.where(or_(title_match, category_match, LibraryDocument.document_type.in_(native_types)) if native_types else or_(title_match, category_match))
        else:
            query = query.where(LibraryDocument.document_type == type_value)
    if legal_status:
        query = query.where(LibraryDocument.legal_status == legal_status.upper())
    if collection_category:
        query = query.where(LibraryDocument.collection_category == collection_category)
    if tax_domain:
        domain_value = tax_domain.upper()
        domain_patterns = {
            "INCOME_TAX": ("%income tax%", "%income%"),
            "VAT_EXEMPTIONS": ("%vat%", "%value added tax%", "%exempt%"),
            "TAX_PROCEDURES_FEES": ("%procedure%", "%fees%", "%fee%", "%commissioner general%"),
            "EXCISE_SPECIAL_LEVIES": ("%excise%", "%tourism%", "%road levy%", "%special levy%"),
            "CUSTOMS_INTERNATIONAL": ("%customs%", "%eac%", "%double taxation%", "%convention%", "%international%"),
        }
        if domain_value in domain_patterns:
            patterns = domain_patterns[domain_value]
            query = query.where(or_(
                *(LibraryDocument.legal_domain.ilike(pattern) for pattern in patterns),
                *(LibraryDocument.title.ilike(pattern) for pattern in patterns),
                *(LibraryDocument.collection_category.ilike(pattern) for pattern in patterns),
            ))
        else:
            query = query.where(LibraryDocument.legal_domain.ilike(domain_value))
    if year:
        query = query.where(LibraryDocument.year == year)
    if language:
        query = query.where(LibraryDocument.language.ilike(language))
    if published_after:
        query = query.where(LibraryDocument.publication_date >= published_after)
    if published_before:
        query = query.where(LibraryDocument.publication_date <= published_before)
    if effective_after:
        query = query.where(LibraryDocument.effective_date >= effective_after)
    if effective_before:
        query = query.where(LibraryDocument.effective_date <= effective_before)
    if effective_tax_year:
        query = query.where(
            LibraryDocument.effective_date >= date(effective_tax_year, 1, 1),
            LibraryDocument.effective_date < date(effective_tax_year + 1, 1, 1),
        )
    search_terms = re.findall(r"[a-z0-9]+", q.casefold())
    broad_tax_law_search = {"tax", "taxes", "taxation"}.intersection(search_terms) and {"law", "laws", "legislation"}.intersection(search_terms)
    exact_reference = re.search(r"\b\d{1,3}\s*/\s*\d{4}\b", q)
    if broad_tax_law_search:
        # A plain-language query such as "tax laws" should show the tax-law
        # collection, including amendment laws, without asking users to set
        # document-type and category filters first.
        query = query.where(LibraryDocument.collection_category.in_([
            "01_Primary_Tax_Legislation",
            "02_Amendment_Laws",
            "03_Regulations_and_Ministerial_Orders",
        ]))
    elif search_terms:
        searchable_fields = (
            LibraryDocument.title,
            LibraryDocument.instrument_number,
            LibraryDocument.year.cast(String),
            LibraryDocument.legal_domain,
            LibraryDocument.gazette_reference,
            LibraryDocument.issuing_authority,
            LibraryDocument.extracted_text,
            LibraryDocument.english_text,
        )
        # Match every word independently so punctuation and wording such as
        # "No.", "N°" and "027/2022" do not prevent an exact law lookup.
        for token in search_terms:
            term = f"%{token}%"
            query = query.where(or_(
                *(field.ilike(term) for field in searchable_fields),
                LibraryDocument.articles.any(and_(
                    LibraryArticle.is_archived.is_(False),
                    or_(LibraryArticle.article_number.ilike(term), LibraryArticle.heading.ilike(term), LibraryArticle.text.ilike(term)),
                )),
            ))
    # Counts reflect the current query and the other selected filters, while
    # leaving applicability itself out so users can see the alternatives.
    # Calculate the compact facet using the same search and non-applicability
    # filters, so counts stay useful while switching applicability.
    count_rows = (await db.execute(
        select(LibraryDocument.legal_status, func.count(LibraryDocument.id))
        .where(query.whereclause)
        .group_by(LibraryDocument.legal_status)
    )).all() if query.whereclause is not None else []
    applicability_counts = {"IN_FORCE": 0, "AMENDED_HISTORICAL": 0, "ALL_DOCUMENTS": sum(count for _, count in count_rows)}
    for status_value, count in count_rows:
        if status_value == "IN_FORCE":
            applicability_counts["IN_FORCE"] += count
        elif status_value in {"NOT_IN_FORCE", "AMENDED", "REPEALED", "SUPERSEDED"}:
            applicability_counts["AMENDED_HISTORICAL"] += count
    if applicability:
        value = applicability.upper()
        if value == "IN_FORCE":
            query = query.where(LibraryDocument.legal_status == "IN_FORCE")
        elif value in {"AMENDED_HISTORICAL", "AMENDED", "HISTORICAL"}:
            query = query.where(LibraryDocument.legal_status.in_(("NOT_IN_FORCE", "AMENDED", "REPEALED", "SUPERSEDED")))
        elif value not in {"ALL_DOCUMENTS", "ALL"}:
            raise HTTPException(status_code=422, detail="Choose a valid applicability filter")
    # Put the newest instruments first, regardless of collection category.
    query = query.order_by(
        LibraryDocument.year.desc().nullslast(),
        LibraryDocument.title,
    ).limit(limit)
    documents = (await db.execute(query)).scalars().unique().all()
    results: list[LibrarySearchResult] = []
    normalized = q.strip().casefold()
    reference_digits = re.sub(r"\D", "", exact_reference.group()) if exact_reference else ""
    for document in documents:
        await db.refresh(document, attribute_names=["articles"])
        # The standalone staff library can search extracted article text while
        # keeping its review state visible. Case-source pickers still require
        # verified article text before it can be cited in a Legal Opinion.
        active_articles = [
            article for article in document.articles
            if not article.is_archived
            and (not published_only or article.verification_status == "VERIFIED")
        ]
        matching = [article for article in active_articles if search_terms and all(
            token in " ".join((article.article_number or "", article.heading or "", article.text or "")).casefold()
            for token in search_terms
        ) and not broad_tax_law_search]
        if matching:
            for article in matching[:10]:
                source_text = article.text
                match_index = source_text.casefold().find(normalized)
                excerpt = source_text[max(0, match_index - 100):match_index + 280].strip() if match_index >= 0 else source_text[:380]
                results.append(LibrarySearchResult(result_type="ARTICLE", document=_document_response(document), article=LibraryArticleResponse.model_validate(article), excerpt=excerpt, exact_reference_match=article.article_number.casefold() == normalized))
        else:
            source_text = document.extracted_text or ""
            match_index = source_text.casefold().find(normalized) if normalized else -1
            excerpt = (source_text[max(0, match_index - 100):match_index + 280] if match_index >= 0 else source_text[:380]).strip()
            document_reference_digits = re.sub(r"\D", "", document.instrument_number or "")
            results.append(LibrarySearchResult(
                result_type="DOCUMENT",
                document=_document_response(document),
                excerpt=excerpt,
                exact_reference_match=bool(reference_digits and reference_digits == document_reference_digits),
            ))
        if len(results) >= limit:
            break
    return LibrarySearchResponse(results=results[:limit], applicability_counts=applicability_counts)


@router.get("/documents/{document_id}", response_model=LibraryDocumentResponse)
async def get_library_document(document_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_library_access(current_user)
    document = await db.scalar(select(LibraryDocument).where(LibraryDocument.id == document_id))
    if document is None or document.is_archived:
        raise HTTPException(status_code=404, detail="Legal document not found")
    await db.refresh(document, attribute_names=["articles"])
    if current_user.role != ADMIN:
        document.articles = [article for article in document.articles if not article.is_archived]
    return _document_response(document, include_articles=True, include_archived_articles=current_user.role == ADMIN)


@router.get("/documents/{document_id}/relations", response_model=list[LibraryRelatedDocumentResponse])
async def get_library_document_relations(document_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_library_access(current_user)
    document = await db.get(LibraryDocument, document_id)
    if document is None or document.is_archived:
        raise HTTPException(status_code=404, detail="Legal document not found")
    relations = (await db.execute(select(LibraryRelation).where(or_(LibraryRelation.source_document_id == document_id, LibraryRelation.target_document_id == document_id)))).scalars().all()
    related_records = []
    for relation in relations:
        related_id = relation.target_document_id if relation.source_document_id == document_id else relation.source_document_id
        related = await db.get(LibraryDocument, related_id)
        if related is None or related.is_archived:
            continue
        related_records.append(LibraryRelatedDocumentResponse(id=related.id, title=related.title, instrument_number=related.instrument_number, year=related.year, language=related.language, legal_status=related.legal_status, import_status=related.import_status, is_archived=related.is_archived, relation_type=relation.relation_type))
    return related_records


@router.post("/admin/documents/{document_id}/relations", response_model=LibraryRelatedDocumentResponse, status_code=201)
async def create_library_document_relation(document_id: uuid.UUID, data: LibraryRelationInput, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    if document_id == data.related_document_id:
        raise HTTPException(status_code=422, detail="A legal document cannot be related to itself")
    source = await db.get(LibraryDocument, document_id)
    target = await db.get(LibraryDocument, data.related_document_id)
    if source is None or target is None:
        raise HTTPException(status_code=404, detail="Both legal documents must exist before linking them")
    existing = await db.scalar(select(LibraryRelation).where(LibraryRelation.source_document_id == source.id, LibraryRelation.target_document_id == target.id, LibraryRelation.relation_type == data.relation_type))
    if existing:
        raise HTTPException(status_code=409, detail="These legal documents already have that relationship")
    db.add(LibraryRelation(source_document_id=source.id, target_document_id=target.id, relation_type=data.relation_type, created_by_id=current_user.id))
    db.add(LibraryAuditEvent(actor_id=current_user.id, action="DOCUMENT_RELATION_CREATED", record_type="DOCUMENT", record_id=source.id, details={"target_document_id": str(target.id), "relation_type": data.relation_type}))
    await db.commit()
    return LibraryRelatedDocumentResponse(id=target.id, title=target.title, instrument_number=target.instrument_number, year=target.year, language=target.language, legal_status=target.legal_status, import_status=target.import_status, is_archived=target.is_archived, relation_type=data.relation_type)


@router.get("/documents/{document_id}/file")
async def library_document_file(document_id: uuid.UUID, download: bool = False, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_library_access(current_user)
    document = await db.scalar(select(LibraryDocument).where(LibraryDocument.id == document_id))
    if document is None or document.is_archived:
        raise HTTPException(status_code=404, detail="Legal document not found")
    path = _safe_storage_path(document.storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Original PDF is unavailable")
    db.add(LibraryAuditEvent(actor_id=current_user.id, action="DOCUMENT_DOWNLOADED" if download else "DOCUMENT_OPENED", record_type="DOCUMENT", record_id=document.id, details={"download": download}))
    await db.commit()
    disposition = "attachment" if download else "inline"
    return FileResponse(path, media_type="application/pdf", filename=document.original_filename, content_disposition_type=disposition, headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


@router.post("/admin/import/pdf", response_model=LibraryImportResponse, status_code=201)
async def import_pdf(file: UploadFile = File(...), previous_version_id: uuid.UUID | None = None, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    name = Path(file.filename or "legal-document.pdf").name[:255]
    if Path(name).suffix.lower() != ".pdf":
        raise HTTPException(status_code=415, detail="Upload one PDF document")
    # UploadFile is spooled to disk by Starlette. Hash and inspect it in bounded
    # chunks so a 250+ MB source is never copied into application memory.
    def inspect_upload(stream):
        stream.seek(0)
        digest = hashlib.sha256()
        prefix = bytearray()
        buffered = bytearray()
        total = 0
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_SINGLE_PDF_UPLOAD_BYTES:
                stream.seek(0)
                return total, None, bytes(prefix), None
            digest.update(chunk)
            if len(prefix) < 5:
                prefix.extend(chunk[:5 - len(prefix)])
            if buffered is not None:
                if total <= MAX_SINGLE_PDF_BYTES:
                    buffered.extend(chunk)
                else:
                    buffered = None
        stream.seek(0)
        return total, digest.hexdigest(), bytes(prefix), bytes(buffered) if buffered is not None else None

    size_bytes, digest, signature, content = await run_in_threadpool(inspect_upload, file.file)
    if size_bytes > MAX_SINGLE_PDF_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="PDF exceeds the safe 300 MiB individual-upload limit")
    if not signature.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="The uploaded file does not contain a valid PDF signature")
    if previous_version_id and await db.get(LibraryDocument, previous_version_id) is None:
        raise HTTPException(status_code=404, detail="Previous version not found")
    record = LibraryImport(filename=name, import_type="PDF", status="PROCESSING", summary={}, created_by_id=current_user.id)
    db.add(record)
    await db.flush()
    if content is not None:
        item, _ = await _record_pdf(db, record, name, content, current_user, previous_version_id)
    else:
        duplicate = await db.scalar(select(LibraryDocument).where(LibraryDocument.sha256 == digest).limit(1))
        if duplicate:
            item = LibraryImportItem(import_id=record.id, filename=name, status="DUPLICATE", message="This file already exists in the Legal Library.", document_id=duplicate.id, sha256=digest)
            db.add(item)
        else:
            storage_key = uuid.uuid4().hex
            destination_dir = settings.legal_library_upload_dir
            destination_dir.mkdir(parents=True, exist_ok=True)
            destination = _safe_storage_path(storage_key)

            def copy_upload(stream, path):
                stream.seek(0)
                with path.open("wb") as output:
                    while chunk := stream.read(1024 * 1024):
                        output.write(chunk)

            try:
                await run_in_threadpool(copy_upload, file.file, destination)
            except Exception:
                destination.unlink(missing_ok=True)
                await db.rollback()
                raise HTTPException(status_code=500, detail="The original PDF could not be safely stored") from None
            document = LibraryDocument(
                title="", original_filename=SAFE_FILENAME.sub("_", name)[:255], storage_key=storage_key,
                content_type="application/pdf", size_bytes=size_bytes, sha256=digest,
                extracted_text=None, extraction_status="PENDING", extraction_method=None,
                extraction_error="Automatic extraction is deferred for PDFs over 25 MiB; original file retained for Admin review.",
                import_status="PENDING_REVIEW", legal_status="UNKNOWN", previous_version_id=previous_version_id,
                created_by_id=current_user.id, updated_by_id=current_user.id,
            )
            db.add(document)
            await db.flush()
            item = LibraryImportItem(import_id=record.id, filename=name, status="PENDING_REVIEW", message="Original PDF saved safely. Automatic text extraction is deferred above 25 MiB; review metadata and articles before publishing.", document_id=document.id, sha256=digest)
            db.add(item)
            db.add(LibraryAuditEvent(actor_id=current_user.id, action="DOCUMENT_IMPORTED", record_type="DOCUMENT", record_id=document.id, details={"import_id": str(record.id), "filename": name, "extraction_status": "PENDING", "extraction_deferred": True}))
    db.add(LibraryAuditEvent(actor_id=current_user.id, action="IMPORT_CREATED", record_type="IMPORT", record_id=record.id, details={"type": "PDF"}))
    return await _finish_import(db, record, [item])


@router.post("/admin/import/zip", response_model=LibraryImportResponse, status_code=201)
async def import_zip(file: UploadFile = File(...), current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    name = Path(file.filename or "legal-documents.zip").name[:255]
    content = await file.read(MAX_ZIP_BYTES + 1)
    if len(content) > MAX_ZIP_BYTES:
        raise HTTPException(status_code=413, detail="ZIP archive exceeds the 50 MB upload limit")
    if not content.startswith(b"PK\x03\x04"):
        raise HTTPException(status_code=415, detail="The uploaded file is not a valid ZIP archive")
    try:
        archive = zipfile.ZipFile(io.BytesIO(content))
        entries = [entry for entry in archive.infolist() if not entry.is_dir()]
    except (zipfile.BadZipFile, OSError):
        raise HTTPException(status_code=422, detail="The ZIP archive is damaged or unsupported") from None
    if len(entries) > MAX_ZIP_ENTRIES:
        raise HTTPException(status_code=413, detail=f"ZIP archives may contain at most {MAX_ZIP_ENTRIES} files")
    if sum(entry.file_size for entry in entries) > MAX_ZIP_EXPANDED_BYTES:
        raise HTTPException(status_code=413, detail="ZIP expanded content exceeds the 200 MB safety limit")
    record = LibraryImport(filename=name, import_type="ZIP", status="PROCESSING", summary={}, created_by_id=current_user.id)
    db.add(record)
    await db.flush()
    items: list[LibraryImportItem] = []
    for entry in entries:
        archive_path = PurePosixPath(entry.filename.replace("\\", "/"))
        display_name = SAFE_FILENAME.sub("_", archive_path.name)[:255] or "unnamed-file"
        if archive_path.is_absolute() or ".." in archive_path.parts or entry.flag_bits & 0x1:
            item = LibraryImportItem(import_id=record.id, filename=display_name, status="FAILED", message="Unsafe or encrypted archive entry rejected.")
            db.add(item); items.append(item); continue
        if not display_name.lower().endswith(".pdf"):
            item = LibraryImportItem(import_id=record.id, filename=display_name, status="UNSUPPORTED", message="Only PDF documents are imported from ZIP archives.")
            db.add(item); items.append(item); continue
        if entry.file_size > MAX_ZIP_PDF_BYTES:
            item = LibraryImportItem(import_id=record.id, filename=display_name, status="FAILED", message="PDF exceeds the 25 MB per-document limit.")
            db.add(item); items.append(item); continue
        try:
            pdf_content = archive.read(entry)
        except (RuntimeError, zipfile.BadZipFile, OSError):
            item = LibraryImportItem(import_id=record.id, filename=display_name, status="FAILED", message="Archive entry could not be read safely.")
            db.add(item); items.append(item); continue
        item, _ = await _record_pdf(db, record, display_name, pdf_content, current_user)
        items.append(item)
    if not items:
        item = LibraryImportItem(import_id=record.id, filename=name, status="FAILED", message="The archive contained no files to import.")
        db.add(item); items.append(item)
    db.add(LibraryAuditEvent(actor_id=current_user.id, action="IMPORT_CREATED", record_type="IMPORT", record_id=record.id, details={"type": "ZIP", "files": len(entries)}))
    return await _finish_import(db, record, items)


@router.get("/admin/documents", response_model=list[LibraryDocumentResponse])
async def admin_documents(q: str = Query(default="", max_length=240), include_archived: bool = True, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    query = select(LibraryDocument)
    if not include_archived:
        query = query.where(LibraryDocument.is_archived.is_(False))
    if q.strip():
        term = f"%{q.strip()}%"
        query = query.where(or_(LibraryDocument.title.ilike(term), LibraryDocument.original_filename.ilike(term), LibraryDocument.instrument_number.ilike(term), LibraryDocument.extracted_text.ilike(term), LibraryDocument.articles.any(or_(LibraryArticle.article_number.ilike(term), LibraryArticle.heading.ilike(term), LibraryArticle.text.ilike(term)))))
    docs = (await db.execute(query.order_by(LibraryDocument.updated_at.desc()).limit(200))).scalars().unique().all()
    for doc in docs:
        await db.refresh(doc, attribute_names=["articles"])
    return [_document_response(doc) for doc in docs]


@router.get("/admin/imports", response_model=list[LibraryImportResponse])
async def admin_imports(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    records = (await db.execute(select(LibraryImport).order_by(LibraryImport.created_at.desc()).limit(100))).scalars().all()
    responses = []
    for record in records:
        items = list((await db.execute(select(LibraryImportItem).where(LibraryImportItem.import_id == record.id))).scalars().all())
        responses.append(LibraryImportResponse(id=record.id, filename=record.filename, import_type=record.import_type, status=record.status, summary=record.summary, created_at=record.created_at, items=items))
    return responses


@router.patch("/admin/documents/{document_id}", response_model=LibraryDocumentResponse)
async def update_library_document(document_id: uuid.UUID, data: LibraryDocumentUpdate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    document = await db.get(LibraryDocument, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Legal document not found")
    values = data.model_dump()
    values["source_url"] = str(values["source_url"]) if values["source_url"] else None
    for key, value in values.items():
        setattr(document, key, value)
    document.updated_by_id = current_user.id
    db.add(LibraryAuditEvent(actor_id=current_user.id, action="DOCUMENT_UPDATED", record_type="DOCUMENT", record_id=document.id, details={"fields": sorted(data.model_fields_set)}))
    await db.commit()
    document = await _load_document_response(db, document.id)
    return _document_response(document)


@router.post("/admin/documents/{document_id}/archive", response_model=LibraryDocumentResponse)
async def archive_library_document(document_id: uuid.UUID, restore: bool = False, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    document = await db.get(LibraryDocument, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Legal document not found")
    document.is_archived = not restore
    document.updated_by_id = current_user.id
    db.add(LibraryAuditEvent(actor_id=current_user.id, action="DOCUMENT_RESTORED" if restore else "DOCUMENT_ARCHIVED", record_type="DOCUMENT", record_id=document.id, details={}))
    await db.commit()
    document = await _load_document_response(db, document.id)
    return _document_response(document)


@router.post("/admin/documents/{document_id}/extract", response_model=LibraryDocumentResponse)
async def retry_library_extraction(document_id: uuid.UUID, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    document = await db.get(LibraryDocument, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Legal document not found")
    path = _safe_storage_path(document.storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Original PDF is unavailable")
    if path.stat().st_size > MAX_SINGLE_PDF_BYTES:
        raise HTTPException(status_code=413, detail="Automatic extraction is limited to PDFs up to 25 MiB. The original file remains available for review.")
    extraction = await run_in_threadpool(extract_document, path.read_bytes(), "application/pdf")
    document.extracted_text = extraction.text
    document.extraction_status = extraction.status
    document.extraction_method = extraction.method
    document.extraction_error = extraction.error
    document.extraction_attempted_at = datetime.now(timezone.utc)
    if extraction.text:
        existing = await db.scalar(select(func.count()).select_from(LibraryArticle).where(LibraryArticle.document_id == document.id))
        if not existing:
            for order, (number, heading, article_text) in enumerate(_article_suggestions(extraction.text)):
                db.add(LibraryArticle(document_id=document.id, article_number=number, heading=heading, text=article_text, verification_status="NEEDS_REVIEW", sort_order=order, created_by_id=current_user.id, updated_by_id=current_user.id))
    document.updated_by_id = current_user.id
    db.add(LibraryAuditEvent(actor_id=current_user.id, action="DOCUMENT_EXTRACTION_RETRIED", record_type="DOCUMENT", record_id=document.id, details={"extraction_status": extraction.status}))
    await db.commit()
    document = await _load_document_response(db, document.id)
    return _document_response(document)


@router.post("/admin/documents/{document_id}/articles", response_model=LibraryArticleResponse, status_code=201)
async def add_library_article(document_id: uuid.UUID, data: LibraryArticleInput, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    document = await db.get(LibraryDocument, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Parent law not found")
    article = LibraryArticle(document_id=document.id, **data.model_dump(), created_by_id=current_user.id, updated_by_id=current_user.id)
    db.add(article)
    await db.flush()
    db.add(LibraryAuditEvent(actor_id=current_user.id, action="ARTICLE_CREATED", record_type="ARTICLE", record_id=article.id, details={"document_id": str(document.id), "article_number": article.article_number}))
    await db.commit()
    await db.refresh(article)
    return article


@router.patch("/admin/articles/{article_id}", response_model=LibraryArticleResponse)
async def update_library_article(article_id: uuid.UUID, data: LibraryArticleUpdate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    article = await db.get(LibraryArticle, article_id)
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")
    for key, value in data.model_dump().items():
        setattr(article, key, value)
    article.updated_by_id = current_user.id
    db.add(LibraryAuditEvent(actor_id=current_user.id, action="ARTICLE_UPDATED", record_type="ARTICLE", record_id=article.id, details={"fields": sorted(data.model_fields_set)}))
    await db.commit()
    await db.refresh(article)
    return article


@router.post("/admin/articles/{article_id}/archive", response_model=LibraryArticleResponse)
async def archive_library_article(article_id: uuid.UUID, restore: bool = False, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    article = await db.get(LibraryArticle, article_id)
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")
    article.is_archived = not restore
    article.updated_by_id = current_user.id
    db.add(LibraryAuditEvent(actor_id=current_user.id, action="ARTICLE_RESTORED" if restore else "ARTICLE_ARCHIVED", record_type="ARTICLE", record_id=article.id, details={}))
    await db.commit()
    await db.refresh(article)
    return article


@router.post("/admin/documents/{document_id}/relations", status_code=201)
async def relate_library_documents(document_id: uuid.UUID, target_document_id: uuid.UUID, relation_type: str = Query(pattern="^(AMENDS|REPEALS|REPLACES|IMPLEMENTS|CONSOLIDATES|RELATED_TO)$"), current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    if document_id == target_document_id or await db.get(LibraryDocument, document_id) is None or await db.get(LibraryDocument, target_document_id) is None:
        raise HTTPException(status_code=422, detail="Choose two different existing legal documents")
    relation = LibraryRelation(source_document_id=document_id, target_document_id=target_document_id, relation_type=relation_type, created_by_id=current_user.id)
    db.add(relation)
    db.add(LibraryAuditEvent(actor_id=current_user.id, action="DOCUMENT_RELATION_ADDED", record_type="DOCUMENT", record_id=document_id, details={"target_document_id": str(target_document_id), "relation_type": relation_type}))
    await db.commit()
    return {"id": str(relation.id), "source_document_id": str(document_id), "target_document_id": str(target_document_id), "relation_type": relation_type}
