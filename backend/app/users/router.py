import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.authentication.models import RefreshSession
from app.config import settings
from app.database import get_db
from app.departments.models import Department
from app.dependencies import get_current_user, require_roles
from app.security.passwords import hash_password
from app.security.rbac import ADMIN, PROTOTYPE_ROLES
from app.users.models import AdminAuditEvent, User, UserInvitation
from app.users.schemas import InvitationAccept, InvitationResponse, UserAdminResponse, UserCreate, UserResponse, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])
INVITATION_TTL = timedelta(days=2)
RESET_TTL = timedelta(hours=1)


def _issue_link(user_id: uuid.UUID, purpose: str, db: AsyncSession):
    token = secrets.token_urlsafe(36)
    now = datetime.now(timezone.utc)
    ttl = RESET_TTL if purpose == "PASSWORD_RESET" else INVITATION_TTL
    row = UserInvitation(user_id=user_id, token_hash=hashlib.sha256(token.encode()).hexdigest(), purpose=purpose, expires_at=now + ttl)
    db.add(row)
    return f"{settings.frontend_url.rstrip('/')}/set-password?token={token}"


def _is_expired(expires_at: datetime, now: datetime) -> bool:
    # SQLite test databases may return naive datetimes for timezone-aware columns.
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at <= now


async def _admin_user_response(db: AsyncSession, user: User) -> UserAdminResponse:
    now = datetime.now(timezone.utc)
    pending = await db.scalar(select(UserInvitation.id).where(UserInvitation.user_id == user.id, UserInvitation.purpose == "INVITATION", UserInvitation.consumed_at.is_(None), UserInvitation.expires_at > now).limit(1))
    return UserAdminResponse.model_validate({**UserResponse.model_validate(user).model_dump(), "invitation_pending": bool(pending)})


async def _require_user_department(db: AsyncSession, department_id: uuid.UUID | None) -> None:
    legal_department = await db.scalar(
        select(Department).where(
            Department.code == settings.user_department_code,
            Department.unit_type == "DEPARTMENT",
            Department.is_active.is_(True),
        )
    )
    if legal_department is None:
        raise HTTPException(
            status_code=503,
            detail=f"{settings.user_department_name} is not configured as an active department",
        )
    if department_id != legal_department.id:
        raise HTTPException(
            status_code=422,
            detail=f"UMURAGE user accounts must belong to {settings.user_department_name}",
        )


@router.get("/", response_model=list[UserAdminResponse])
async def list_users(db: AsyncSession = Depends(get_db), current_user: User = Depends(require_roles(ADMIN))):
    del current_user
    users = (await db.execute(select(User).order_by(User.full_name, User.email))).scalars().all()
    return [await _admin_user_response(db, user) for user in users]


@router.post("/", response_model=InvitationResponse, status_code=status.HTTP_201_CREATED)
async def create_user(data: UserCreate, db: AsyncSession = Depends(get_db), current_user: User = Depends(require_roles(ADMIN))):
    if data.role not in PROTOTYPE_ROLES:
        raise HTTPException(status_code=422, detail="Select an authorised UMURAGE role")
    if await db.scalar(select(User.id).where(User.email == data.email)):
        raise HTTPException(status_code=409, detail="Email already exists")
    await _require_user_department(db, data.department_id)
    user = User(email=data.email, full_name=data.full_name.strip(), password_hash=hash_password(secrets.token_urlsafe(48)), role=data.role, department_id=data.department_id, is_active=False, is_sample=False)
    db.add(user)
    await db.flush()
    link = _issue_link(user.id, "INVITATION", db)
    db.add(AdminAuditEvent(actor_id=current_user.id, target_user_id=user.id, event_type="USER_INVITED", details={"email": user.email, "role": user.role, "department_id": str(user.department_id) if user.department_id else None}))
    await db.commit()
    await db.refresh(user)
    response = await _admin_user_response(db, user)
    return InvitationResponse(**response.model_dump(), invitation_url=link, email_delivery="Email is not configured. Copy this one-time invitation link and deliver it securely; the link expires in 48 hours.")


@router.patch("/{user_id}", response_model=UserAdminResponse)
async def update_user(user_id: uuid.UUID, data: UserUpdate, db: AsyncSession = Depends(get_db), current_user: User = Depends(require_roles(ADMIN))):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    updates = data.model_dump(exclude_unset=True)
    reason = updates.pop("reason", None)
    if "role" in updates and updates["role"] not in PROTOTYPE_ROLES:
        raise HTTPException(status_code=422, detail="Select an authorised UMURAGE role")
    if updates.get("email") and updates["email"] != user.email and await db.scalar(select(User.id).where(User.email == updates["email"])):
        raise HTTPException(status_code=409, detail="Email already exists")
    if "department_id" in updates:
        await _require_user_department(db, updates["department_id"])
    old_role, old_active, old_department = user.role, user.is_active, user.department_id
    old_email, old_name = user.email, user.full_name
    for field, value in updates.items():
        setattr(user, field, value)
    details: dict[str, str | None] = {}
    event_type = "USER_UPDATED"
    if old_role != user.role:
        details.update(previous_role=old_role, new_role=user.role)
        event_type = "USER_ROLE_CHANGED"
    if old_department != user.department_id:
        details.update(previous_department_id=str(old_department) if old_department else None, new_department_id=str(user.department_id) if user.department_id else None)
    if old_email != user.email:
        details.update(previous_email=old_email, new_email=user.email)
    if old_name != user.full_name:
        details.update(previous_name=old_name, new_name=user.full_name)
    revoke_sessions = old_role != user.role or old_active != user.is_active
    if revoke_sessions:
        user.token_version += 1
        await db.execute(update(RefreshSession).where(RefreshSession.user_id == user.id, RefreshSession.revoked_at.is_(None)).values(revoked_at=datetime.now(timezone.utc)))
        if old_active != user.is_active:
            event_type = "ACCOUNT_ACTIVATED" if user.is_active else "ACCOUNT_DEACTIVATED"
    if not details:
        details["updated"] = "true"
    db.add(AdminAuditEvent(actor_id=current_user.id, target_user_id=user.id, event_type=event_type, details=details, reason=reason))
    await db.commit()
    await db.refresh(user)
    return await _admin_user_response(db, user)


@router.post("/{user_id}/resend-invitation", response_model=InvitationResponse)
async def resend_invitation(user_id: uuid.UUID, db: AsyncSession = Depends(get_db), current_user: User = Depends(require_roles(ADMIN))):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if user.is_active:
        raise HTTPException(status_code=409, detail="This account is already active. Use password reset instead.")
    now = datetime.now(timezone.utc)
    await db.execute(update(UserInvitation).where(UserInvitation.user_id == user.id, UserInvitation.purpose == "INVITATION", UserInvitation.consumed_at.is_(None)).values(consumed_at=now))
    link = _issue_link(user.id, "INVITATION", db)
    db.add(AdminAuditEvent(actor_id=current_user.id, target_user_id=user.id, event_type="INVITATION_RESENT", details={"email": user.email}))
    await db.commit()
    response = await _admin_user_response(db, user)
    return InvitationResponse(**response.model_dump(), invitation_url=link, email_delivery="Email is not configured. Copy this one-time invitation link and deliver it securely; the link expires in 48 hours.")


@router.post("/{user_id}/reset-password", response_model=InvitationResponse)
async def reset_password(user_id: uuid.UUID, db: AsyncSession = Depends(get_db), current_user: User = Depends(require_roles(ADMIN))):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    now = datetime.now(timezone.utc)
    await db.execute(update(UserInvitation).where(UserInvitation.user_id == user.id, UserInvitation.purpose == "PASSWORD_RESET", UserInvitation.consumed_at.is_(None)).values(consumed_at=now))
    link = _issue_link(user.id, "PASSWORD_RESET", db)
    db.add(AdminAuditEvent(actor_id=current_user.id, target_user_id=user.id, event_type="PASSWORD_RESET_REQUESTED", details={"email": user.email}))
    await db.commit()
    response = await _admin_user_response(db, user)
    return InvitationResponse(**response.model_dump(), invitation_url=link, email_delivery="Email is not configured. Copy this one-time password setup link and deliver it securely; the link expires in 1 hour.")


@router.post("/accept-invitation", response_model=UserResponse)
async def accept_invitation(data: InvitationAccept, db: AsyncSession = Depends(get_db)):
    now = datetime.now(timezone.utc)
    token_hash = hashlib.sha256(data.token.encode()).hexdigest()
    invite = await db.scalar(select(UserInvitation).where(UserInvitation.token_hash == token_hash).with_for_update())
    if invite is None or invite.consumed_at is not None or _is_expired(invite.expires_at, now):
        raise HTTPException(status_code=400, detail="This account setup link is invalid, expired, or already used")
    user = await db.get(User, invite.user_id)
    if user is None or (invite.purpose == "INVITATION" and user.is_active):
        raise HTTPException(status_code=400, detail="This account setup link is no longer valid")
    user.password_hash = hash_password(data.password)
    if invite.purpose == "INVITATION":
        user.is_active = True
    user.token_version += 1
    invite.consumed_at = now
    await db.execute(update(RefreshSession).where(RefreshSession.user_id == user.id, RefreshSession.revoked_at.is_(None)).values(revoked_at=now))
    db.add(AdminAuditEvent(actor_id=user.id, target_user_id=user.id, event_type="ACCOUNT_SETUP_COMPLETED" if invite.purpose == "INVITATION" else "PASSWORD_RESET_COMPLETED", details={}))
    await db.commit()
    await db.refresh(user)
    return user


@router.get("/audit", response_model=list[dict])
async def list_admin_audit(db: AsyncSession = Depends(get_db), current_user: User = Depends(require_roles(ADMIN))):
    del current_user
    events = (await db.execute(select(AdminAuditEvent).order_by(AdminAuditEvent.created_at.desc()).limit(500))).scalars().all()
    return [{"id": str(event.id), "actor_id": str(event.actor_id), "target_user_id": str(event.target_user_id) if event.target_user_id else None, "event_type": event.event_type, "details": event.details, "reason": event.reason, "created_at": event.created_at} for event in events]
