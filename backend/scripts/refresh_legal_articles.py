"""Re-extract complete, review-only article wording from stored library PDFs.

Dry-run is the default. --apply preserves article IDs and manually reviewed
records, updates only unreviewed text, and records an audit event per document.
It never rewrites original PDFs or creates plain-language legal interpretations.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

from sqlalchemy import select

# Register all SQLAlchemy models and string-based relationships before the
# first ORM query. This is normally done when Uvicorn imports the app.
import app.main  # noqa: F401
from app.database import AsyncSessionLocal
from app.legal_library.models import LibraryArticle, LibraryAuditEvent, LibraryDocument
from app.legal_library.router import _article_suggestions, _safe_storage_path
from app.users.models import User


def _extract(path: Path) -> dict:
    worker = Path(__file__).with_name("extract_legal_pdf.py")
    try:
        result = subprocess.run(
            [sys.executable, str(worker), str(path)],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if result.returncode == 0:
            return json.loads(result.stdout)
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        pass
    return {"status": "FAILED", "text": None, "method": None}


def _key(number: str, heading: str | None) -> tuple[str, str]:
    return number.strip().casefold(), " ".join((heading or "").casefold().split())


async def refresh(apply: bool) -> dict[str, int]:
    stats: Counter[str] = Counter()
    async with AsyncSessionLocal() as db:
        admin = await db.scalar(select(User).where(User.role == "ADMIN", User.is_active.is_(True)).order_by(User.created_at).limit(1))
        if apply and admin is None:
            raise RuntimeError("An active ADMIN account is required to audit article refreshes.")
        docs = (await db.scalars(select(LibraryDocument).order_by(LibraryDocument.created_at))).all()
        for document_number, document in enumerate(docs, start=1):
            path = _safe_storage_path(document.storage_key)
            if not path.is_file() or path.stat().st_size > 25 * 1024 * 1024:
                stats["skipped_file"] += 1
                continue
            extracted = await asyncio.to_thread(_extract, path)
            print(f"PDF extraction progress: {document_number}/{len(docs)}", flush=True)
            if extracted.get("status") != "COMPLETED" or not extracted.get("text"):
                stats["extraction_unavailable"] += 1
                continue
            suggestions = _article_suggestions(extracted["text"])
            if not suggestions:
                stats["no_articles_found"] += 1
                continue
            stats["documents_read"] += 1
            stats["suggestions_found"] += len(suggestions)
            current = (await db.scalars(select(LibraryArticle).where(LibraryArticle.document_id == document.id).order_by(LibraryArticle.sort_order))).all()
            audit_ids = set((await db.scalars(
                select(LibraryAuditEvent.record_id).where(
                    LibraryAuditEvent.record_type == "ARTICLE",
                    LibraryAuditEvent.action.in_(["ARTICLE_CREATED", "ARTICLE_UPDATED"]),
                )
            )).all())
            by_key: dict[tuple[str, str], list[LibraryArticle]] = defaultdict(list)
            for article in current:
                if not article.is_archived:
                    by_key[_key(article.article_number, article.heading)].append(article)
            used: set[object] = set()
            added = updated = 0
            for order, (number, heading, full_text) in enumerate(suggestions):
                candidates = by_key.get(_key(number, heading), [])
                candidate = next((row for row in candidates if row.id not in used and (row.id in audit_ids or row.verification_status == "VERIFIED")), None)
                if candidate is not None:
                    used.add(candidate.id)
                    stats["reviewed_preserved"] += 1
                    continue
                candidate = next((row for row in sorted(candidates, key=lambda row: len(row.text)) if row.id not in used), None)
                if candidate is not None:
                    used.add(candidate.id)
                    if len(full_text) > len(candidate.text):
                        if apply:
                            candidate.text = full_text
                            candidate.updated_by_id = admin.id
                            candidate.verification_status = "NEEDS_REVIEW"
                        updated += 1
                    else:
                        stats["already_complete"] += 1
                    continue
                # Existing reviewed records are kept; add only when this
                # article number and heading are not already represented.
                if candidates:
                    stats["reviewed_preserved"] += 1
                    continue
                added += 1
                if apply:
                    db.add(LibraryArticle(
                        document_id=document.id,
                        article_number=number,
                        heading=heading,
                        text=full_text,
                        language=None,
                        verification_status="NEEDS_REVIEW",
                        sort_order=order,
                        created_by_id=admin.id,
                        updated_by_id=admin.id,
                    ))
            stats["article_rows_to_update"] += updated
            stats["article_rows_to_add"] += added
            if apply:
                document.extracted_text = extracted["text"]
                document.extraction_status = extracted["status"]
                document.extraction_method = extracted.get("method")
                document.extraction_error = extracted.get("error")
                document.updated_by_id = admin.id
                db.add(LibraryAuditEvent(
                    actor_id=admin.id,
                    action="ARTICLE_EXTRACTION_REFRESHED",
                    record_type="DOCUMENT",
                    record_id=document.id,
                    details={"updated_articles": updated, "added_articles": added, "review_required": True},
                ))
                await db.commit()
    return dict(stats)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Write reviewed-safe article text updates to the local configured database")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(refresh(args.apply)), sort_keys=True))
    if not args.apply:
        print("Dry-run only. No database records were changed. Article text remains unverified until Admin review.")


if __name__ == "__main__":
    main()
