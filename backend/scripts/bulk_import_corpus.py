#!/usr/bin/env python3
"""Import the RRA legal corpus into UMURAGE's Legal Library and Cloudflare R2.

The importer is additive and resumable: source files are deduplicated by SHA-256,
each document is committed separately, and every document remains pending Admin
review with an UNKNOWN legal status. It never publishes a law automatically.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import sys
import uuid
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
sys.path.insert(0, str(BACKEND_ROOT))

from app.audit.models import AuditLog  # noqa: E402,F401
from app.audit.service import write_audit  # noqa: E402
from app.cases.document_extraction import ExtractionResult, extract_document_path  # noqa: E402
from app.config import settings  # noqa: E402
from app.departments.models import Department  # noqa: E402,F401 - registers CaseRecord relationships
from app.legal_library.models import (  # noqa: E402
    LibraryArticle,
    LibraryAuditEvent,
    LibraryDocument,
    LibraryImport,
    LibraryImportItem,
)
from app.legal_library.router import _article_suggestions  # noqa: E402
from app.storage import StorageConfigurationError, document_storage  # noqa: E402
from app.users.models import User  # noqa: E402


CHUNK_CHARS = 2_400
CHUNK_OVERLAP = 250
INSTRUMENT_NUMBER = re.compile(
    r"(?:law|order|rules?|regulation|decree)\s*(?:n[°ºo]\.?\s*)?([0-9]{1,3}\s*/\s*[0-9]{4})",
    re.IGNORECASE,
)
YEAR_PATTERN = re.compile(r"\b((?:19|20)\d{2})\b")
VALID_CATEGORY = re.compile(r"^[A-Za-z0-9_-]{1,80}$")


@dataclass(frozen=True)
class CorpusFile:
    path: Path
    title: str
    filename: str
    category: str
    source_url: str | None
    instrument_number: str | None
    year: int | None
    sha256: str
    size_bytes: int


def repair_common_mojibake(value: str) -> str:
    if any(marker in value for marker in ("Ã", "Â", "â€™", "â€“", "â€”")):
        try:
            fixed = value.encode("latin-1").decode("utf-8")
            if fixed.count("�") <= value.count("�"):
                return fixed
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return value


def safe_source_url(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    candidate = value.strip()
    parsed = urlsplit(candidate)
    if parsed.scheme != "https" or not parsed.hostname or not (
        parsed.hostname == "rra.gov.rw" or parsed.hostname.endswith(".rra.gov.rw")
    ):
        return None
    return candidate[:2048]


def metadata_number(title: str, candidate: object) -> str | None:
    if isinstance(candidate, str) and re.fullmatch(r"\s*\d{1,3}\s*/\s*\d{4}\s*", candidate) and candidate.strip().upper() != "N/A":
        return re.sub(r"\s+", "", candidate.strip())
    match = INSTRUMENT_NUMBER.search(title)
    return re.sub(r"\s+", "", match.group(1)) if match else None


def metadata_year(title: str, number: str | None) -> int | None:
    if number:
        try:
            return int(number.split("/")[-1])
        except ValueError:
            pass
    match = YEAR_PATTERN.search(title)
    return int(match.group(1)) if match else None


def classify_document(title: str, category: str) -> str:
    normalized = title.casefold()
    # Rulings, instructions and judgments are not Acts, even when the original
    # collection folder grouped them with legislation.
    if any(term in normalized for term in ("public ruling", "court", "judgment", "ruling case", "rcoma")):
        return "OTHER"
    if "commissioner general" in normalized or "cg rules" in normalized:
        return "OTHER"
    if any(term in normalized for term in ("ministerial order", "presidential order", "prime minister's order")):
        return "ORDER"
    if "decree" in normalized:
        return "DECREE"
    if "regulation" in normalized:
        return "REGULATION"
    if category in {"01_Primary_Tax_Legislation", "02_Amendment_Laws"} and re.search(r"\blaw\b", normalized):
        return "LAW"
    return "OTHER"


def tax_domain(title: str) -> str | None:
    value = title.casefold()
    if "income tax" in value or "taxes on income" in value or "direct tax" in value:
        return "Income Tax"
    if "value added tax" in value or re.search(r"\bvat\b", value) or "exempt" in value:
        return "VAT & Exemptions"
    if any(term in value for term in ("customs", "double taxation", "eac", "international")):
        return "Customs & International"
    if any(term in value for term in ("excise", "consumption tax", "special levy", "road levy")):
        return "Excise & Special Levies"
    if any(term in value for term in ("procedure", "fees", "fee", "amicable settlement")):
        return "Tax Procedures & Fees"
    return None


def chunk_text(text: str, max_chars: int = CHUNK_CHARS, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Create deterministic overlapping text chunks for future embedding support."""
    clean = " ".join(text.split())
    if not clean:
        return []
    if len(clean) <= max_chars:
        return [clean]
    result: list[str] = []
    start = 0
    while start < len(clean):
        end = min(start + max_chars, len(clean))
        if end < len(clean):
            boundary = clean.rfind(" ", start + max_chars // 2, end)
            if boundary > start:
                end = boundary
        result.append(clean[start:end].strip())
        if end >= len(clean):
            break
        start = max(end - overlap, start + 1)
    return result


def hash_file(path: Path) -> tuple[str, int, bytes]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        signature = stream.read(5)
        if not signature.startswith(b"%PDF-"):
            raise ValueError("File content is not a PDF")
        digest.update(signature)
        size += len(signature)
        while block := stream.read(1024 * 1024):
            digest.update(block)
            size += len(block)
    return digest.hexdigest(), size, signature


def load_corpus(corpus_root: Path) -> tuple[list[CorpusFile], list[CorpusFile], list[dict[str, str]]]:
    root = corpus_root.resolve()
    inventory_file = root / "umurage_inventory.json"
    if not inventory_file.is_file():
        raise ValueError(f"Inventory file is missing: {inventory_file}")
    inventory = json.loads(inventory_file.read_text(encoding="utf-8-sig"))
    if not isinstance(inventory, list):
        raise ValueError("Inventory must be a JSON list")
    records: list[CorpusFile] = []
    duplicates: list[CorpusFile] = []
    errors: list[dict[str, str]] = []
    seen_hashes: set[str] = set()
    for index, item in enumerate(inventory, start=1):
        if not isinstance(item, dict):
            errors.append({"item": str(index), "error": "Inventory row is not an object"})
            continue
        relative = item.get("local_path")
        category = item.get("category")
        title = repair_common_mojibake(str(item.get("official_title") or "").strip())
        if not isinstance(relative, str) or not isinstance(category, str) or not VALID_CATEGORY.fullmatch(category) or not title:
            errors.append({"item": str(index), "error": "Required title, path or category metadata is invalid"})
            continue
        path = (root / relative).resolve()
        if root not in path.parents or path.suffix.casefold() != ".pdf" or not path.is_file():
            errors.append({"item": title[:120], "error": "PDF path is missing or outside the corpus directory"})
            continue
        try:
            digest, size, _ = hash_file(path)
        except (OSError, ValueError):
            errors.append({"item": title[:120], "error": "PDF could not be validated or read"})
            continue
        original_number = item.get("law_number")
        number = metadata_number(title, original_number)
        record = CorpusFile(
            path=path,
            title=title[:500],
            filename=path.name[:255],
            category=category,
            source_url=safe_source_url(item.get("source_url")),
            instrument_number=number,
            year=metadata_year(title, number),
            sha256=digest,
            size_bytes=size,
        )
        if digest in seen_hashes:
            duplicates.append(record)
            continue
        seen_hashes.add(digest)
        records.append(record)
    return records, duplicates, errors


def chunks_for_extraction(extraction: ExtractionResult) -> tuple[list[tuple[str, str | None, str]], int]:
    if not extraction.text:
        return [], 0
    articles = _article_suggestions(extraction.text)
    chunk_total = sum(len(chunk_text(article_text)) for _, _, article_text in articles)
    if not articles:
        chunk_total = len(chunk_text(extraction.text))
    return articles, chunk_total


def load_neon_branch() -> str:
    env_value = __import__("os").getenv("NEON_BRANCH")
    if env_value:
        return env_value.strip()
    local_context = REPO_ROOT / ".neon"
    if local_context.is_file():
        try:
            branch = json.loads(local_context.read_text(encoding="utf-8")).get("branch")
            if isinstance(branch, str):
                return branch
        except (OSError, json.JSONDecodeError):
            pass
    return "unknown"


def validate_database_target() -> tuple[str, str]:
    database_url = settings.migration_database_url
    parsed = urlsplit(database_url)
    if parsed.scheme not in {"postgresql+asyncpg", "postgresql", "postgres"} or not parsed.hostname:
        raise ValueError("A valid Neon PostgreSQL connection is required")
    if not parsed.hostname.endswith(".neon.tech"):
        raise ValueError("Refusing import: the configured database is not a Neon endpoint")
    database_name = parsed.path.lstrip("/").split("/", 1)[0] or "unknown"
    return database_name, load_neon_branch()


def instrument_status_message(extraction: ExtractionResult, article_count: int) -> str:
    if extraction.status != "COMPLETED":
        return "Original PDF stored. Text extraction needs Admin review: " + (extraction.error or "no searchable text found")
    if article_count == 0:
        return "PDF text extracted. No article headings were confidently identified; review the original PDF."
    return f"PDF stored and {article_count} article section(s) extracted for review."


async def find_existing_hashes(session_factory, records: list[CorpusFile], actor_email: str) -> tuple[uuid.UUID, str, set[str]]:
    """Read the importer identity and existing hashes with bounded retries."""
    hashes = [record.sha256 for record in records]
    for attempt in range(1, 4):
        try:
            async with session_factory() as session:
                actor = await session.scalar(select(User).where(
                    User.email.ilike(actor_email),
                    User.role == "ADMIN",
                    User.is_active.is_(True),
                ))
                if actor is None:
                    raise ValueError("The selected importer must be an existing active ADMIN account in the target database.")
                actor_id, actor_name = actor.id, actor.full_name
                existing: set[str] = set()
                # A lost connection can fail a query in the middle of the
                # response. Keep each lookup small and retry with a fresh session.
                for offset in range(0, len(hashes), 25):
                    batch = hashes[offset:offset + 25]
                    if batch:
                        rows = await session.scalars(select(LibraryDocument.sha256).where(LibraryDocument.sha256.in_(batch)))
                        existing.update(rows.all())
                return actor_id, actor_name, existing
        except ValueError:
            raise
        except SQLAlchemyError:
            if attempt == 3:
                raise RuntimeError("The Neon connection was interrupted while checking existing library records. No import was started; check the connection and retry the dry run.") from None
            await asyncio.sleep(attempt)
    raise RuntimeError("Could not read the Neon library records.")


async def run(args: argparse.Namespace) -> int:
    corpus_root = Path(args.corpus).resolve()
    records, corpus_duplicates, inventory_errors = load_corpus(corpus_root)
    database_name, branch = validate_database_target()
    if args.apply and branch.casefold() == "production" and not args.confirm_production:
        raise ValueError("The selected Neon branch is production. Re-run with --confirm-production after reviewing the dry-run.")
    if args.apply and not document_storage.uses_r2:
        raise ValueError("R2 credentials are not available to this local script. Configure the four R2_* variables locally without sharing them.")
    if args.actor_email is None:
        raise ValueError("Specify --actor-email for an existing active Admin who will be recorded as importer.")

    database_url = settings.migration_database_url
    engine = create_async_engine(database_url, pool_pre_ping=True)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        actor_id, actor_name, existing = await find_existing_hashes(session_factory, records, args.actor_email.strip())

        if document_storage.uses_r2:
            await asyncio.to_thread(document_storage.verify_bucket)
        elif not args.dry_run:
            raise ValueError("R2 storage is required for a non-dry-run import.")

        seen = set(existing)
        preflight_duplicates: list[CorpusFile] = list(corpus_duplicates)
        duplicate_count = len(corpus_duplicates)
        extraction_failures = 0
        article_count = 0
        chunk_count = 0
        extraction_summaries: Counter[str] = Counter()
        preflight_rows: list[tuple[CorpusFile, ExtractionResult, list[tuple[str, str | None, str]], int, bool]] = []
        for record in records:
            duplicate = record.sha256 in seen
            if duplicate:
                duplicate_count += 1
                preflight_duplicates.append(record)
                continue
            seen.add(record.sha256)
            extraction = await asyncio.to_thread(extract_document_path, record.path, "application/pdf")
            articles, chunks = chunks_for_extraction(extraction)
            extraction_summaries[extraction.status] += 1
            if extraction.status != "COMPLETED":
                extraction_failures += 1
            article_count += len(articles)
            chunk_count += chunks
            preflight_rows.append((record, extraction, articles, chunks, duplicate))

        report = {
            "database": database_name,
            "neon_branch": branch,
            "actor": actor_name,
            "corpus_directory": str(corpus_root),
            "inventory_files": len(records) + len(corpus_duplicates) + len(inventory_errors),
            "valid_unique_pdfs": len(records),
            "duplicate_pdfs_already_in_database_or_corpus": duplicate_count,
            "pdf_size_bytes": sum(row[0].size_bytes for row in preflight_rows),
            "extracted_text_status": dict(extraction_summaries),
            "suggested_article_records": article_count,
            "prepared_text_chunks_for_future_embedding": chunk_count,
            "embedding_status": "not configured; extracted text and article rows provide the current keyword search index",
            "records_created_as": "PENDING_REVIEW with UNKNOWN legal status",
            "inventory_issues": inventory_errors,
            "r2_configured": document_storage.uses_r2,
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if args.dry_run:
            return 0

        import_id = uuid.uuid4()
        async with session_factory() as session:
            async with session.begin():
                actor = await session.get(User, actor_id)
                import_record = LibraryImport(
                    id=import_id,
                    filename="umurage_legal_corpus",
                    import_type="ZIP",
                    status="PROCESSING",
                    summary={"total_files": len(records), "documents_awaiting_review": 0, "duplicates": duplicate_count, "failed_files": len(inventory_errors), "unsupported_files": 0, "successfully_published": 0},
                    created_by_id=actor_id,
                )
                session.add(import_record)
                session.add(LibraryAuditEvent(actor_id=actor_id, action="CORPUS_IMPORT_STARTED", record_type="IMPORT", record_id=import_id, details={"file_count": len(records), "source_directory": corpus_root.name}))
                write_audit(session, actor=actor, action_type="LEGAL_CORPUS_IMPORT_STARTED", entity_type="LegalLibraryImport", entity_id=import_id, entity_reference="UMURAGE Rwanda legal corpus", details={"files": len(records), "branch": branch})

                for record in preflight_duplicates:
                    prior = await session.scalar(select(LibraryDocument).where(LibraryDocument.sha256 == record.sha256).limit(1))
                    session.add(LibraryImportItem(import_id=import_id, filename=record.filename, status="DUPLICATE", message="Matching content already exists in the library; existing record preserved.", document_id=prior.id if prior else None, source_url=record.source_url, sha256=record.sha256, source_metadata={"official_title": record.title, "original_category": record.category}))
                for issue in inventory_errors:
                    session.add(LibraryImportItem(import_id=import_id, filename=issue["item"][:500], status="FAILED", message=issue["error"][:500], source_metadata={"inventory_issue": True}))

        counts: Counter[str] = Counter()
        imported = 0
        duplicated_during_write = 0
        for record, extraction, articles, chunks, _ in preflight_rows:
            storage_key = uuid.uuid5(uuid.NAMESPACE_URL, f"sha256:{record.sha256}").hex
            uploaded = False
            duplicate_hit = False
            try:
                await asyncio.to_thread(document_storage.save_file, "legal_library", storage_key, record.path, "application/pdf")
                uploaded = True
                async with session_factory() as session:
                    async with session.begin():
                        actor = await session.get(User, actor_id)
                        prior = await session.scalar(select(LibraryDocument).where(LibraryDocument.sha256 == record.sha256).limit(1))
                        if prior is not None:
                            session.add(LibraryImportItem(import_id=import_id, filename=record.filename, status="DUPLICATE", message="Matching file hash already exists; existing library record preserved.", document_id=prior.id, source_url=record.source_url, sha256=record.sha256, source_metadata={"official_title": record.title, "original_category": record.category}))
                            duplicate_hit = True
                            duplicated_during_write += 1
                            counts["DUPLICATE"] += 1
                        else:
                            doc_type = classify_document(record.title, record.category)
                            document_id = uuid.uuid4()
                            document = LibraryDocument(
                                id=document_id,
                                title=record.title,
                                instrument_number=record.instrument_number,
                                year=record.year,
                                document_type=doc_type,
                                legal_status="UNKNOWN",
                                source_url=record.source_url,
                                source_website="www.rra.gov.rw" if record.source_url else None,
                                collection_category=record.category,
                                english_text_status="REVIEW_REQUIRED",
                                original_filename=record.filename,
                                storage_key=storage_key,
                                content_type="application/pdf",
                                size_bytes=record.size_bytes,
                                sha256=record.sha256,
                                extracted_text=extraction.text,
                                extraction_status=extraction.status,
                                extraction_method=extraction.method,
                                extraction_error=extraction.error,
                                import_status="PENDING_REVIEW",
                                created_by_id=actor_id,
                                updated_by_id=actor_id,
                                legal_domain=tax_domain(record.title),
                                available_languages=[],
                            )
                            session.add(document)
                            await session.flush()
                            for order, (number, heading, text) in enumerate(articles):
                                # Keep the full extracted article text searchable.
                                session.add(LibraryArticle(
                                    document_id=document_id,
                                    article_number=number,
                                    heading=heading,
                                    text=text,
                                    detailed_description=None,
                                    page_number=None,
                                    language=None,
                                    verification_status="NEEDS_REVIEW",
                                    sort_order=order,
                                    created_by_id=actor_id,
                                    updated_by_id=actor_id,
                                ))
                            summary_message = instrument_status_message(extraction, len(articles))
                            session.add(LibraryImportItem(import_id=import_id, filename=record.filename, status="PENDING_REVIEW", message=summary_message, document_id=document_id, source_url=record.source_url, sha256=record.sha256, source_metadata={
                                "official_title": record.title,
                                "instrument_number": record.instrument_number,
                                "year": record.year,
                                "original_category": record.category,
                                "document_type": doc_type,
                                "suggested_legal_domain": tax_domain(record.title),
                                "suggested_articles": len(articles),
                                "text_chunks_for_future_embedding": chunks,
                                "extraction_status": extraction.status,
                                "extraction_method": extraction.method,
                                "extraction_error": extraction.error,
                                "source_url": record.source_url,
                            }))
                            session.add(LibraryAuditEvent(actor_id=actor_id, action="DOCUMENT_IMPORTED", record_type="DOCUMENT", record_id=document_id, details={"import_id": str(import_id), "filename": record.filename, "sha256": record.sha256, "article_count": len(articles), "legal_status": "UNKNOWN", "import_status": "PENDING_REVIEW"}))
                            write_audit(session, actor=actor, action_type="LEGAL_DOCUMENT_IMPORTED", entity_type="LegalLibraryDocument", entity_id=document_id, entity_reference=record.title, details={"sha256": record.sha256, "article_count": len(articles), "legal_status": "UNKNOWN", "import_status": "PENDING_REVIEW"})
                if duplicate_hit:
                    await asyncio.to_thread(document_storage.delete, "legal_library", storage_key)
                    uploaded = False
                    continue
                imported += 1
                counts["PENDING_REVIEW"] += 1
            except Exception as exc:
                if uploaded:
                    await asyncio.to_thread(document_storage.delete, "legal_library", storage_key)
                async with session_factory() as session:
                    async with session.begin():
                        session.add(LibraryImportItem(import_id=import_id, filename=record.filename, status="FAILED", message=f"Import failed ({type(exc).__name__}); retry after checking R2 and database availability.", source_url=record.source_url, sha256=record.sha256, source_metadata={"official_title": record.title, "original_category": record.category}))
                counts["FAILED"] += 1
                print(f"Import stopped for {record.filename}: {type(exc).__name__}", file=sys.stderr)
                break

        final_status = "COMPLETED_WITH_ERRORS" if counts["FAILED"] or inventory_errors else "COMPLETED"
        async with session_factory() as session:
            async with session.begin():
                import_record = await session.get(LibraryImport, import_id)
                import_record.status = final_status
                import_record.summary = {
                    "total_files": len(records),
                    "documents_awaiting_review": counts["PENDING_REVIEW"],
                    "duplicates": duplicate_count + duplicated_during_write,
                    "failed_files": counts["FAILED"] + len(inventory_errors),
                    "unsupported_files": 0,
                    "successfully_published": 0,
                    "suggested_articles": article_count,
                    "prepared_text_chunks": chunk_count,
                    "embeddings_created": 0,
                }
                actor = await session.get(User, actor_id)
                session.add(LibraryAuditEvent(actor_id=actor_id, action="CORPUS_IMPORT_COMPLETED", record_type="IMPORT", record_id=import_id, details={"status": final_status, "summary": import_record.summary}))
                write_audit(session, actor=actor, action_type="LEGAL_CORPUS_IMPORT_COMPLETED", entity_type="LegalLibraryImport", entity_id=import_id, entity_reference="UMURAGE Rwanda legal corpus", details=import_record.summary)
        print(f"Import record: {import_id}; created {imported} document(s), {counts['DUPLICATE'] + duplicate_count} duplicate(s), {counts['FAILED'] + len(inventory_errors)} failed item(s).")
        return 1 if final_status == "COMPLETED_WITH_ERRORS" else 0
    finally:
        await engine.dispose()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--dry-run", action="store_true", help="Validate corpus, extraction, duplicates, Neon target and R2 without writing data")
    action.add_argument("--apply", action="store_true", help="Upload files to R2 and add pending-review records to Neon")
    parser.add_argument("--corpus", type=Path, default=REPO_ROOT / "umurage_legal_corpus", help="Directory containing umurage_inventory.json and the PDF files")
    parser.add_argument("--actor-email", required=True, help="Email of an existing active ADMIN to record as the importer")
    parser.add_argument("--confirm-production", action="store_true", help="Required when the selected Neon branch is production")
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    try:
        exit_code = asyncio.run(run(arguments))
    except (ValueError, RuntimeError, OSError, json.JSONDecodeError, StorageConfigurationError) as error:
        print(f"Bulk import stopped safely: {error}", file=sys.stderr)
        exit_code = 2
    except SQLAlchemyError:
        if arguments.apply:
            message = "Neon database access failed during import. Some earlier records may already be safely imported; rerun --apply after checking connectivity because matching file hashes are skipped."
        else:
            message = "Neon database access failed during the dry run. No import was started; check the connection and retry."
        print(f"Bulk import stopped safely: {message}", file=sys.stderr)
        exit_code = 2
    raise SystemExit(exit_code)
