import asyncio

from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.departments.models import Department
from app.security.passwords import hash_password
from app.security.rbac import (
    ASSIGNED_STAFF,
    COMMISSIONER,
    COMMISSIONER_GENERAL,
    DIRECTOR,
    SUPERVISOR,
)
from app.users.models import User


SAMPLE_PASSWORD = "SAMPLE-Only-Password-123"


async def seed() -> None:
    async with AsyncSessionLocal() as db:
        department = (await db.execute(select(Department).where(Department.code == "SAMPLE-LAW"))).scalar_one_or_none()
        if department is None:
            department = Department(
                name="SAMPLE — Placeholder Law Department",
                code="SAMPLE-LAW",
                is_active=True,
                is_sample=True,
            )
            db.add(department)
            await db.flush()

        users = [
            ("assigned.staff@example.test", "SAMPLE — Assigned Staff", ASSIGNED_STAFF),
            ("supervisor@example.test", "SAMPLE — Supervisor", SUPERVISOR),
            ("director@example.test", "SAMPLE — Director", DIRECTOR),
            ("commissioner@example.test", "SAMPLE — Commissioner", COMMISSIONER),
            ("commissioner.general@example.test", "SAMPLE — Commissioner General", COMMISSIONER_GENERAL),
        ]
        for email, name, role in users:
            existing = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
            if existing is None:
                db.add(
                    User(
                        email=email,
                        full_name=name,
                        password_hash=hash_password(SAMPLE_PASSWORD),
                        role=role,
                        department_id=department.id,
                        is_active=True,
                        is_sample=True,
                        token_version=0,
                    )
                )
        await db.commit()


if __name__ == "__main__":
    asyncio.run(seed())
