from fastapi import APIRouter, Depends, Query
from sqlalchemy import cast, func, or_, select, String
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.models import AuditLog
from app.database import get_db
from app.dependencies import require_roles
from app.security.rbac import ADMIN
from app.users.models import User

router = APIRouter(prefix="/admin/audit-logs", tags=["admin audit"])


@router.get("")
async def list_audit_logs(
    q: str | None = Query(default=None, max_length=200),
    action_type: str | None = Query(default=None, max_length=80),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_roles(ADMIN)),
):
    query = select(AuditLog)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.where(or_(AuditLog.actor_name.ilike(term), AuditLog.entity_reference.ilike(term), cast(AuditLog.details, String).ilike(term)))
    if action_type:
        query = query.where(AuditLog.action_type == action_type)
    total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
    actions = (await db.execute(select(AuditLog.action_type).distinct().order_by(AuditLog.action_type))).scalars().all()
    rows = (await db.execute(query.order_by(AuditLog.timestamp.desc(), AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size))).scalars().all()
    return {
        "items": [{"id": str(row.id), "timestamp": row.timestamp, "actor_name": row.actor_name,
                   "action_type": row.action_type, "entity_type": row.entity_type,
                   "entity_reference": row.entity_reference, "details": row.details} for row in rows],
        "page": page, "page_size": page_size, "total": total, "pages": (total + page_size - 1) // page_size,
        "action_types": actions,
    }
