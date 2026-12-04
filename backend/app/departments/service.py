from fastapi import HTTPException, status

from app.departments.models import Department
from app.departments.repository import DepartmentRepository
from app.departments.schemas import DepartmentCreate


class DepartmentService:
    def __init__(self, repository: DepartmentRepository):
        self.repository = repository

    async def list(self) -> list[Department]:
        return await self.repository.list_active()

    async def create(self, data: DepartmentCreate, actor=None) -> Department:
        if await self.repository.get_by_name(data.name):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Department already exists")
        return await self.repository.add(Department(**data.model_dump()), actor=actor)
