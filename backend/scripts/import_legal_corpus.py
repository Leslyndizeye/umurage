"""Import an existing local RRA corpus into the central library.

Dry-run is the default. Publishing is never performed by this script; all new
records remain pending Admin review. It never contacts RRA or overwrites files.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import asyncio
import hashlib
import json
import re
import shutil
import subprocess
import sys
import unicodedata
import uuid
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from sqlalchemy import select

from app.cases import models as _case_models  # register cross-module ORM relationships
from app.config import settings
from app.database import AsyncSessionLocal
from app.departments import models as _department_models  # register User.department relationship
from app.legal_library.models import LibraryArticle, LibraryAuditEvent, LibraryDocument, LibraryImport, LibraryImportItem
from app.legal_library.router import _article_suggestions, _safe_storage_path
from app.users.models import User


def extract_pdf_bounded(path: Path):
    """Run extraction out of process so a malformed PDF cannot hang the importer."""
    worker = Path(__file__).with_name("extract_legal_pdf.py")
    try:
        result = subprocess.run([sys.executable, str(worker), str(path)], capture_output=True, text=True, timeout=20, check=False)
        if result.returncode == 0:
            from app.cases.document_extraction import ExtractionResult
            value = json.loads(result.stdout)
            return ExtractionResult(value["status"], value.get("text"), value.get("method"), value.get("error"))
    except (subprocess.TimeoutExpired, OSError, json.JSONDecodeError):
        pass
    from app.cases.document_extraction import ExtractionResult
    return ExtractionResult("FAILED", None, None, "Text extraction timed out or the PDF could not be read safely.")


def load_manifest(path: Path) -> list[dict]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    rows = raw if isinstance(raw, list) else raw.get("documents", [])
    if not isinstance(rows, list):
        raise ValueError("Inventory must be a list or contain a documents list")
    return [row for row in rows if isinstance(row, dict)]


def resolve_pdf(root: Path, local_path: str) -> Path:
    relative = PurePosixPath(local_path.replace("\\", "/"))
    if relative.is_absolute() or any(part in {"", ".", ".."} for part in relative.parts):
        raise ValueError("Unsafe inventory path")
    resolved_root = root.resolve()
    target = (resolved_root / Path(*relative.parts)).resolve()
    if resolved_root not in target.parents:
        raise ValueError("Inventory path escaped corpus directory")
    if target.is_file():
        return target

    # The download script sanitizes/truncates filenames, so older inventory
    # paths may not exactly match their PDF names. Resolve only a unique
    # normalized basename within the already validated corpus root.
    normalize = lambda value: re.sub(
        r"[^a-z0-9]+", "", unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().casefold()
    )
    expected = normalize(relative.as_posix())
    matches = []
    for path in root.rglob("*.pdf"):
        normalized_candidate = normalize(path.relative_to(root).as_posix())
        if normalized_candidate == expected or (
            len(normalized_candidate) >= 30 and expected.startswith(normalized_candidate)
        ):
            matches.append(path.resolve())
    matches = [path for path in matches if resolved_root in path.parents]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise ValueError("Inventory filename matches more than one PDF")
    raise FileNotFoundError("PDF referenced by inventory was not found")


def _hash_and_validate_pdf(path: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as source:
        if source.read(5) != b"%PDF-":
            raise ValueError("File content is not a PDF")
        source.seek(0)
        while chunk := source.read(1024 * 1024):
            size += len(chunk)
            if size > 300 * 1024 * 1024:
                raise ValueError("PDF exceeds the safe 300 MB corpus-import limit")
            digest.update(chunk)
    return size, digest.hexdigest()


async def import_corpus(root: Path, admin_email: str, commit: bool) -> dict[str, int]:
    root = root.resolve()
    manifest_path = root / "umurage_inventory.json"
    rows = load_manifest(manifest_path)
    if not rows:
        raise ValueError("Inventory contains no document records")
    summary = {"discovered": len(rows), "imported": 0, "duplicates": 0, "failed": 0, "english_text": 0, "review_required": 0, "article_suggestions": 0, "failed_items": []}

    async with AsyncSessionLocal() as db:
        admin = await db.scalar(select(User).where(User.email == admin_email, User.role == "ADMIN", User.is_active.is_(True)))
        if admin is None:
            raise ValueError("An active ADMIN account matching --admin-email is required")
        record = None
        if commit:
            record = LibraryImport(filename=manifest_path.name, import_type="FOLDER", status="PROCESSING", summary={}, created_by_id=admin.id)
            db.add(record)
            await db.flush()
        storage_paths: list[Path] = []
        prepared: list[dict] = []
        local_hashes: dict[str, uuid.UUID] = {}
        try:
            executor = ThreadPoolExecutor(max_workers=4)
            for index, row in enumerate(rows, start=1):
                title = str(row.get("official_title") or "").strip()[:500]
                source_url = row.get("source_url") if isinstance(row.get("source_url"), str) else None
                category = row.get("category") if isinstance(row.get("category"), str) else None
                local = row.get("local_path")
                filename = PurePosixPath(str(local or "document.pdf").replace("\\", "/")).name[:500]
                digest: str | None = None
                source_meta = {"local_path": local, "source_page_url": row.get("source_page_url"), "collected_at": row.get("collected_at"), "category_review_status": row.get("category_review_status"), "manifest_legal_status_ignored": row.get("legal_status")}
                try:
                    if not isinstance(local, str):
                        raise ValueError("Missing local_path in inventory")
                    path = resolve_pdf(root, local)
                    content_size, digest = _hash_and_validate_pdf(path)
                    manifest_digest = row.get("sha256")
                    if manifest_digest and manifest_digest != digest:
                        raise ValueError("PDF hash does not match the inventory")
                    existing = await db.scalar(select(LibraryDocument.id).where(LibraryDocument.sha256 == digest).limit(1))
                    if existing or digest in local_hashes:
                        summary["duplicates"] += 1
                        document_id = existing or local_hashes[digest]
                        prepared.append({"row": row, "filename": filename, "source_url": source_url, "category": category, "title": title, "path": path, "content_size": content_size, "digest": digest, "source_meta": source_meta, "duplicate_id": document_id, "index": index})
                    else:
                        document_id = uuid.uuid4()
                        local_hashes[digest] = document_id
                        # Keep large original PDFs available for review, but
                        # defer extraction beyond the same 25 MiB indexing
                        # limit used by the authenticated library endpoint.
                        future = executor.submit(extract_pdf_bounded, path) if content_size <= 25 * 1024 * 1024 else None
                        prepared.append({"row": row, "filename": filename, "source_url": source_url, "category": category, "title": title, "path": path, "content_size": content_size, "digest": digest, "source_meta": source_meta, "document_id": document_id, "future": future, "index": index})
                except (OSError, ValueError) as error:
                    summary["failed"] += 1
                    summary["failed_items"].append({"filename": filename, "reason": str(error)[:300]})
                    if commit and record is not None:
                        db.add(LibraryImportItem(import_id=record.id, filename=filename, status="FAILED", message=str(error)[:500], source_url=source_url, source_metadata=source_meta))
            for entry in prepared:
                filename, source_url, digest, source_meta = entry["filename"], entry["source_url"], entry["digest"], entry["source_meta"]
                if "duplicate_id" in entry:
                    item_status, item_message, document_id = "DUPLICATE", "Matching PDF hash already exists in the Legal Library or this import.", entry["duplicate_id"]
                else:
                    print(f"Extracting PDF {entry['index']}/{len(rows)}", flush=True)
                    if entry["future"] is None:
                        from app.cases.document_extraction import ExtractionResult
                        extraction = ExtractionResult("PENDING", None, None, "Automatic extraction is deferred for legal corpus PDFs over 25 MiB; the original is available for Admin review.")
                    else:
                        extraction = entry["future"].result()
                    row, category, title, path = entry["row"], entry["category"], entry["title"], entry["path"]
                    suggestions = _article_suggestions(extraction.text or "")
                    language = row.get("language") if isinstance(row.get("language"), str) else None
                    if language and language.casefold() in {"en", "eng", "english"}:
                        summary["english_text"] += 1
                    else:
                        summary["review_required"] += 1
                    summary["article_suggestions"] += len(suggestions)
                    summary["imported"] += 1
                    document_id = entry["document_id"]
                    item_status, item_message = "PENDING_REVIEW", "Imported as unverified. Admin review is required before publication."
                    if commit:
                        storage_key = uuid.uuid4().hex
                        destination = _safe_storage_path(storage_key)
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        with path.open("rb") as source, destination.open("wb") as target:
                            shutil.copyfileobj(source, target, length=1024 * 1024)
                        storage_paths.append(destination)
                        document = LibraryDocument(
                            id=document_id, title=title,
                            instrument_number=row.get("law_number") if isinstance(row.get("law_number"), str) and row.get("law_number") != "N/A" else None,
                            document_type="LAW" if category == "01_Primary_Tax_Legislation" else "OTHER",
                            language=language, available_languages=[language] if language else [],
                            english_text_status="REVIEW_REQUIRED", legal_domain="Tax" if category else None,
                            legal_status="UNKNOWN", source_url=source_url,
                            source_website="Rwanda Revenue Authority" if source_url and "rra.gov.rw" in source_url.lower() else None,
                            collection_category=category, original_filename=filename[-255:], storage_key=storage_key,
                            content_type="application/pdf", size_bytes=entry["content_size"], sha256=digest,
                            extracted_text=extraction.text, extraction_status=extraction.status,
                            extraction_method=extraction.method, extraction_error=extraction.error,
                            extraction_attempted_at=datetime.now(timezone.utc), import_status="PENDING_REVIEW",
                            created_by_id=admin.id, updated_by_id=admin.id,
                        )
                        db.add(document)
                        await db.flush()
                        for order, (number, heading, text) in enumerate(suggestions):
                            db.add(LibraryArticle(document_id=document_id, article_number=number, heading=heading, text=text, language=language, verification_status="NEEDS_REVIEW", sort_order=order, created_by_id=admin.id, updated_by_id=admin.id))
                if commit and record is not None:
                    db.add(LibraryImportItem(import_id=record.id, filename=filename, status=item_status, message=item_message, document_id=document_id, source_url=source_url, sha256=digest, source_metadata=source_meta))
            executor.shutdown(wait=True)
            if commit and record is not None:
                record.status = "COMPLETED_WITH_ERRORS" if summary["failed"] else "COMPLETED"
                record.summary = {**summary, "documents_awaiting_review": summary["imported"], "successfully_published": 0}
                db.add(LibraryAuditEvent(actor_id=admin.id, action="CORPUS_IMPORTED", record_type="IMPORT", record_id=record.id, details={key: value for key, value in summary.items() if key != "failed_items"}))
                await db.commit()
        except Exception:
            await db.rollback()
            for path in storage_paths:
                path.unlink(missing_ok=True)
            raise
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--admin-email", required=True)
    parser.add_argument("--commit", action="store_true", help="Write imported records. Without this option, only inspect and verify.")
    args = parser.parse_args()
    summary = asyncio.run(import_corpus(args.corpus, args.admin_email, args.commit))
    print(json.dumps({"mode": "commit" if args.commit else "dry-run", **summary}, indent=2))


if __name__ == "__main__":
    main()
