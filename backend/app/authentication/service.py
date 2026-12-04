from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select

from app.authentication.models import RefreshSession
from app.security.jwt import create_access_token, create_refresh_token, decode_refresh_token
from app.security.passwords import verify_password
from app.users.models import User
from app.users.repository import UserRepository
from app.audit.service import write_audit
from app.audit.models import AuditLog


class AuthenticationService:
    def __init__(self, repository: UserRepository):
        self.repository = repository

    async def login(self, email: str, password: str) -> tuple[User, str, str]:
        user = await self.repository.get_by_email(email.lower())
        if user is None or not user.is_active or not verify_password(password, user.password_hash):
            self.repository.db.add(AuditLog(
                actor_id=None,
                actor_name="Unverified account",
                action_type="AUTH_LOGIN_FAILED",
                entity_type="User",
                entity_reference=email.strip().lower()[:500],
                details={"credential_rejected": True},
            ))
            await self.repository.db.commit()
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

        access = create_access_token(str(user.id), user.role, user.token_version)
        refresh = create_refresh_token(str(user.id), user.role, user.token_version)
        self.repository.db.add(self._refresh_session(refresh, user.id))
        write_audit(self.repository.db, actor=user, action_type="AUTH_LOGIN", entity_type="User", entity_id=user.id, entity_reference=user.email)
        await self.repository.db.commit()
        return user, access, refresh

    async def refresh(self, payload: dict) -> tuple[str, str]:
        jti = payload.get("jti")
        if not isinstance(jti, str):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
        result = await self.repository.db.execute(
            select(RefreshSession).where(RefreshSession.jti == jti).with_for_update()
        )
        session = result.scalar_one_or_none()
        now = datetime.now(timezone.utc)
        if session is None or session.revoked_at is not None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session revoked")
        user = await self.repository.get_by_id(payload["sub"])
        if user is None or not user.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session revoked")
        if user.token_version != int(payload.get("token_version", -1)):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session revoked")
        session.revoked_at = now
        access = create_access_token(str(user.id), user.role, user.token_version)
        refresh = create_refresh_token(str(user.id), user.role, user.token_version)
        self.repository.db.add(self._refresh_session(refresh, user.id))
        write_audit(self.repository.db, actor=user, action_type="AUTH_REFRESH", entity_type="User", entity_id=user.id, entity_reference=user.email)
        await self.repository.db.commit()
        return access, refresh

    @staticmethod
    def _refresh_session(token: str, user_id) -> RefreshSession:
        payload = decode_refresh_token(token)
        if not payload or not isinstance(payload.get("jti"), str) or not payload.get("exp"):
            raise RuntimeError("Generated refresh token is missing required session claims")
        return RefreshSession(
            jti=payload["jti"],
            user_id=user_id,
            expires_at=datetime.fromtimestamp(payload["exp"], timezone.utc),
        )
