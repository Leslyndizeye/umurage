from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.departments.models import Department


class DepartmentRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_active(self) -> list[Department]:
        result = await self.db.execute(
            select(Department).where(Department.is_active.is_(True)).order_by(Department.name)
        )
        return list(result.scalars().all())

    async def get_by_name(self, name: str) -> Department | None:
        result = await self.db.execute(select(Department).where(Department.name == name))
        return result.scalar_one_or_none()

    async def add(self, department: Department, actor=None) -> Department:
        from app.audit.service import write_audit
        self.db.add(department)
        write_audit(self.db, actor=actor, action_type="DEPARTMENT_CREATED", entity_type="Department", entity_id=department.id, entity_reference=department.name, details={"code": department.code, "unit_type": department.unit_type})
        await self.db.commit()
        await self.db.refresh(department)
        return department
