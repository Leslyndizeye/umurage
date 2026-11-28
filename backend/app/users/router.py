from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import require_roles
from app.security.rbac import COMMISSIONER, COMMISSIONER_GENERAL, DIRECTOR
from app.users.repository import UserRepository
from app.users.schemas import UserCreate, UserResponse
from app.users.service import UserService

router = APIRouter(prefix="/users", tags=["users"])
ADMIN_ROLES = (COMMISSIONER, COMMISSIONER_GENERAL, DIRECTOR)


@router.post("/", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    data: UserCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_roles(*ADMIN_ROLES)),
):
    del current_user
    return await UserService(UserRepository(db)).create(data)
