from fastapi import HTTPException, status

from app.security.passwords import hash_password
from app.security.rbac import PROTOTYPE_ROLES
from app.users.models import User
from app.users.repository import UserRepository
from app.users.schemas import UserCreate


class UserService:
    def __init__(self, repository: UserRepository):
        self.repository = repository

    async def create(self, data: UserCreate) -> User:
        if data.role not in PROTOTYPE_ROLES:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid prototype role")
        if await self.repository.get_by_email(str(data.email)):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already exists")

        user = User(
            email=str(data.email).lower(),
            full_name=data.full_name,
            password_hash=hash_password(data.password),
            role=data.role,
            department_id=data.department_id,
            is_sample=data.is_sample,
        )
        return await self.repository.add(user)
