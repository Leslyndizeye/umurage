from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.cases.models import CaseRecord
from app.database import get_db
from app.dependencies import get_current_user
from app.users.models import User

router = APIRouter(prefix="/dashboard", tags=["dashboard"])
CASE_ROLES = {"ADMIN", "ASSIGNED_STAFF", "SUPERVISOR", "DIRECTOR", "COMMISSIONER", "COMMISSIONER_GENERAL"}


@router.get("/overview")
async def overview(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Return counts and a short list from the same case-access scope as /cases."""
    if current_user.role not in CASE_ROLES:
        raise HTTPException(status_code=403, detail="Case overview permission required")

    is_admin = current_user.role == "ADMIN"
    scope = (
        CaseRecord.status != "DELETED"
        if is_admin
        else or_(
            CaseRecord.registrar_id == current_user.id,
            CaseRecord.assigned_officer_id == current_user.id,
            CaseRecord.supervisor_id == current_user.id,
        )
    )
    counts_result = await db.execute(
        select(CaseRecord.status, func.count(CaseRecord.id))
        .where(scope)
        .group_by(CaseRecord.status)
    )
    status_counts = {status: count for status, count in counts_result.all()}

    personal_counts = await db.execute(
        select(
            func.count(CaseRecord.id).filter(CaseRecord.registrar_id == current_user.id),
            func.count(CaseRecord.id).filter(
                CaseRecord.registrar_id == current_user.id, CaseRecord.status == "DRAFT"
            ),
            func.count(CaseRecord.id).filter(CaseRecord.assigned_officer_id == current_user.id),
            func.count(CaseRecord.id).filter(CaseRecord.supervisor_id == current_user.id),
        ).where(scope)
    )
    registered, drafts, assigned, supervised = personal_counts.one()

    workflow_result = await db.execute(select(CaseRecord.workflow_stage, func.count(CaseRecord.id)).where(scope, CaseRecord.workflow_stage.is_not(None)).group_by(CaseRecord.workflow_stage))
    workflow_counts = {stage: count for stage, count in workflow_result.all()}

    recent_result = await db.execute(
        select(
            CaseRecord.id,
            CaseRecord.reference,
            CaseRecord.title,
            CaseRecord.request_type,
            CaseRecord.status,
            CaseRecord.updated_at,
            CaseRecord.registration_step,
            User.full_name.label("registrar_name"),
        )
        .join(User, User.id == CaseRecord.registrar_id)
        .where(scope)
        .order_by(CaseRecord.updated_at.desc())
        .limit(8)
    )
    recent_cases = [
        {
            "id": str(row.id),
            "reference": row.reference,
            "title": row.title,
            "request_type": row.request_type,
            "status": row.status,
            "updated_at": row.updated_at,
            "registrar_name": row.registrar_name if is_admin else None,
            "registration_step": row.registration_step if is_admin else None,
        }
        for row in recent_result.all()
    ]

    total_users = await db.scalar(select(func.count(User.id))) if current_user.role == "ADMIN" else None
    return {
        "role": current_user.role,
        "as_of": datetime.now().astimezone(),
        "metrics": {
            "accessible_cases": sum(status_counts.values()),
            "registered_by_me": registered,
            "drafts_by_me": drafts,
            "assigned_to_me": assigned,
            "supervised_by_me": supervised,
            "total_users": total_users,
        },
        "status_counts": status_counts,
        "workflow_counts": workflow_counts,
        "recent_cases": recent_cases,
    }
