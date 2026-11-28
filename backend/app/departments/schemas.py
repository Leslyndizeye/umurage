import uuid
from pydantic import BaseModel, Field


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    code: str | None = Field(default=None, max_length=50)
    is_active: bool = True
    is_sample: bool = True


class DepartmentResponse(BaseModel):
    id: uuid.UUID
    name: str
    code: str | None
    is_active: bool
    is_sample: bool

    model_config = {"from_attributes": True}
