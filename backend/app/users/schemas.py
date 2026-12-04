import uuid

from pydantic import BaseModel, Field, field_validator


class UserCreate(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    full_name: str = Field(min_length=2, max_length=200)
    role: str = Field(min_length=1, max_length=50)
    department_id: uuid.UUID | None = None

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        if value.count("@") != 1:
            raise ValueError("Invalid email address")
        local, domain = value.rsplit("@", 1)
        if not local or "." not in domain:
            raise ValueError("Invalid email address")
        return value


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: str
    department_id: uuid.UUID | None
    is_active: bool
    is_sample: bool

    model_config = {"from_attributes": True}


class UserAdminResponse(UserResponse):
    invitation_pending: bool = False


class UserUpdate(BaseModel):
    email: str | None = Field(default=None, min_length=3, max_length=320)
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    role: str | None = Field(default=None, min_length=1, max_length=50)
    department_id: uuid.UUID | None = None
    is_active: bool | None = None
    reason: str | None = Field(default=None, max_length=1000)

    @field_validator("email")
    @classmethod
    def validate_optional_email(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip().lower()
        if value.count("@") != 1 or "." not in value.rsplit("@", 1)[-1]:
            raise ValueError("Invalid email address")
        return value


class InvitationAccept(BaseModel):
    token: str = Field(min_length=32, max_length=512)
    password: str = Field(min_length=12, max_length=128)


class InvitationResponse(UserAdminResponse):
    invitation_url: str
    email_delivery: str
