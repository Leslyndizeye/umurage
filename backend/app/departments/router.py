from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import require_roles
from app.departments.repository import DepartmentRepository
from app.departments.schemas import DepartmentCreate, DepartmentResponse
from app.departments.service import DepartmentService
from app.security.rbac import COMMISSIONER, COMMISSIONER_GENERAL, DIRECTOR

router = APIRouter(prefix="/departments", tags=["departments"])
ADMIN_ROLES = (COMMISSIONER, COMMISSIONER_GENERAL, DIRECTOR)


@router.get("/", response_model=list[DepartmentResponse])
async def list_departments(db: AsyncSession = Depends(get_db), current_user=Depends(require_roles(*ADMIN_ROLES))):
    del current_user
    return await DepartmentService(DepartmentRepository(db)).list()


@router.post("/", response_model=DepartmentResponse, status_code=status.HTTP_201_CREATED)
async def create_department(
    data: DepartmentCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_roles(*ADMIN_ROLES)),
):
    del current_user
    return await DepartmentService(DepartmentRepository(db)).create(data)
