import uuid
from pydantic import BaseModel, Field


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    code: str | None = Field(default=None, max_length=50)
    is_active: bool = True
    is_sample: bool = True
    parent_id: uuid.UUID | None = None
    unit_type: str = "DEPARTMENT"
    verification_status: str = "AWAITING_CONFIRMATION"


class DepartmentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    parent_id: uuid.UUID | None = None
    is_active: bool | None = None
    unit_type: str | None = None
    verification_status: str | None = None


class DepartmentResponse(BaseModel):
    id: uuid.UUID
    name: str
    code: str | None
    is_active: bool
    is_sample: bool
    parent_id: uuid.UUID | None
    unit_type: str
    verification_status: str

    model_config = {"from_attributes": True}
