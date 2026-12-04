import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import require_roles
from app.departments.repository import DepartmentRepository
from app.departments.models import Department
from app.departments.schemas import DepartmentCreate, DepartmentResponse, DepartmentUpdate
from app.departments.service import DepartmentService
from app.security.rbac import ADMIN, COMMISSIONER_GENERAL

router = APIRouter(prefix="/departments", tags=["departments"])
ADMIN_ROLES = (ADMIN, COMMISSIONER_GENERAL)
UNIT_TYPES = {"EXECUTIVE_OFFICE", "DEPARTMENT", "DIVISION", "UNIT"}
VERIFICATION = {"AWAITING_CONFIRMATION", "PUBLIC_REFERENCE", "CONFIRMED_INTERNAL"}


@router.get("/", response_model=list[DepartmentResponse])
async def list_departments(db: AsyncSession = Depends(get_db), current_user=Depends(require_roles(*ADMIN_ROLES))):
    del current_user
    result = await db.execute(select(Department).order_by(Department.unit_type, Department.name))
    return list(result.scalars())


@router.post("/", response_model=DepartmentResponse, status_code=status.HTTP_201_CREATED)
async def create_department(
    data: DepartmentCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_roles(*ADMIN_ROLES)),
):
    if data.unit_type not in UNIT_TYPES or data.verification_status not in VERIFICATION:
        raise HTTPException(status_code=422, detail="Invalid organizational unit classification")
    if data.parent_id:
        parent = await db.get(Department, data.parent_id)
        if not parent or not parent.is_active or data.unit_type not in {"DIVISION", "UNIT"}:
            raise HTTPException(status_code=422, detail="Select an active parent unit for a division or unit")
    return await DepartmentService(DepartmentRepository(db)).create(data, actor=current_user)


@router.patch("/{department_id}", response_model=DepartmentResponse)
async def update_department(
    department_id: uuid.UUID,
    data: DepartmentUpdate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_roles(*ADMIN_ROLES)),
):
    del current_user
    department = await db.get(Department, department_id)
    if department is None:
        raise HTTPException(status_code=404, detail="Organizational unit not found")
    values = data.model_dump(exclude_unset=True)
    if "unit_type" in values and values["unit_type"] not in UNIT_TYPES:
        raise HTTPException(status_code=422, detail="Invalid organizational unit type")
    if "verification_status" in values and values["verification_status"] not in VERIFICATION:
        raise HTTPException(status_code=422, detail="Invalid catalogue verification status")
    if values.get("parent_id"):
        parent = await db.get(Department, values["parent_id"])
        if not parent or not parent.is_active or parent.id == department.id:
            raise HTTPException(status_code=422, detail="Select a valid active parent unit")
        if values.get("unit_type", department.unit_type) not in {"DIVISION", "UNIT"}:
            raise HTTPException(status_code=422, detail="Only divisions and units can have a parent")
        if parent.parent_id == department.id:
            raise HTTPException(status_code=422, detail="Organizational hierarchy cannot contain a cycle")
    if values.get("is_active") is False:
        children = await db.execute(select(Department.id).where(Department.parent_id == department.id, Department.is_active.is_(True)))
        if children.first():
            raise HTTPException(status_code=409, detail="Move or deactivate child units before deactivating this unit")
    for key, value in values.items():
        setattr(department, key, value)
    from app.audit.service import write_audit
    write_audit(db, actor=current_user, action_type="DEPARTMENT_UPDATED", entity_type="Department", entity_id=department.id, entity_reference=department.name, details={"changed_fields": sorted(values)})
    await db.commit()
    await db.refresh(department)
    return department
