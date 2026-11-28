from fastapi import HTTPException, status

from app.security.jwt import create_access_token, create_refresh_token
from app.security.passwords import verify_password
from app.users.models import User
from app.users.repository import UserRepository


class AuthenticationService:
    def __init__(self, repository: UserRepository):
        self.repository = repository

    async def login(self, email: str, password: str) -> tuple[User, str, str]:
        user = await self.repository.get_by_email(email.lower())
        if user is None or not user.is_active or not verify_password(password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

        access = create_access_token(str(user.id), user.role, user.token_version)
        refresh = create_refresh_token(str(user.id), user.role, user.token_version)
        return user, access, refresh

    async def refresh(self, payload: dict) -> tuple[str, str]:
        user = await self.repository.get_by_id(payload["sub"])
        if user is None or not user.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session revoked")
        if user.token_version != int(payload.get("token_version", -1)):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session revoked")
        access = create_access_token(str(user.id), user.role, user.token_version)
        refresh = create_refresh_token(str(user.id), user.role, user.token_version)
        return access, refresh
