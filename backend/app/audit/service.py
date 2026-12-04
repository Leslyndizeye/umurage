"""Audit adapters that mirror existing domain histories into the global log."""
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.audit.models import AuditLog
from app.cases.models import CaseActivity, CaseRecord
from app.legal_library.models import LibraryArticle, LibraryAuditEvent, LibraryDocument
from app.users.models import AdminAuditEvent, User


def write_audit(session, *, actor, action_type: str, entity_type: str, entity_id=None,
                entity_reference=None, details=None):
    """Add an audit row to the same transaction as the action being recorded."""
    if not actor:
        return
    session.add(AuditLog(
        actor_id=actor.id,
        actor_name=actor.full_name,
        action_type=action_type[:80],
        entity_type=entity_type[:40],
        entity_id=str(entity_id) if entity_id is not None else None,
        entity_reference=str(entity_reference)[:500] if entity_reference else None,
        details=details if isinstance(details, dict) else {},
    ))


def _actor_name(session: Session, actor_id) -> str:
    user = next((item for item in session.identity_map.values() if isinstance(item, User) and item.id == actor_id), None)
    if user:
        return user.full_name
    return session.execute(select(User.full_name).where(User.id == actor_id)).scalar_one_or_none() or "Unknown user"


def _mirror_existing_events(session: Session, _flush_context, _instances):
    """Make legacy case/user/library histories visible in the unified log."""
    if any(isinstance(row, AuditLog) for row in session.dirty) or any(isinstance(row, AuditLog) for row in session.deleted):
        raise ValueError("Audit history is append-only")
    for row in tuple(session.new):
        if isinstance(row, AuditLog):
            continue
        if isinstance(row, CaseActivity):
            case = next((item for item in (*session.identity_map.values(), *session.new) if isinstance(item, CaseRecord) and item.id == row.case_id), None)
            reference = case.reference if case else session.execute(select(CaseRecord.reference).where(CaseRecord.id == row.case_id)).scalar_one_or_none()
            action, entity, entity_id, details = row.event_type, "Case", row.case_id, row.details
        elif isinstance(row, AdminAuditEvent):
            target = next((item for item in (*session.identity_map.values(), *session.new) if isinstance(item, User) and item.id == row.target_user_id), None) if row.target_user_id else None
            reference = (target.email if target else None) or (row.details or {}).get("email")
            action, entity, entity_id = row.event_type, "User", row.target_user_id
            details = {**(row.details or {}), **({"reason": row.reason} if row.reason else {})}
        elif isinstance(row, LibraryAuditEvent):
            action, entity, entity_id, details = row.action, row.record_type.title(), row.record_id, row.details
            model = LibraryArticle if row.record_type == "ARTICLE" else LibraryDocument
            found = next((item for item in (*session.identity_map.values(), *session.new) if isinstance(item, model) and item.id == row.record_id), None)
            reference = (getattr(found, "article_number", None) or getattr(found, "title", None)) if found else None
        else:
            continue
        actor = next((item for item in session.identity_map.values() if isinstance(item, User) and item.id == row.actor_id), None)
        write_audit(session, actor=actor, action_type=action, entity_type=entity, entity_id=entity_id,
                    entity_reference=reference, details=details or {})


event.listen(Session, "before_flush", _mirror_existing_events)
