import asyncio

from sqlalchemy import select

from app.config import settings
from app.database import AsyncSessionLocal, engine
from app.departments.models import Department
from app.security.passwords import hash_password, verify_password
from app.security.rbac import (
    ASSIGNED_STAFF,
    ADMIN,
    COMMISSIONER,
    COMMISSIONER_GENERAL,
    DIRECTOR,
    SUPERVISOR,
)
from app.users.models import User


LOCAL_TEST_PASSWORD = "UMURAGE-Local-Test-Only-2026!"


async def seed() -> None:
    async with AsyncSessionLocal() as db:
        legal_department = await db.scalar(
            select(Department).where(
                Department.code == settings.user_department_code,
                Department.unit_type == "DEPARTMENT",
                Department.is_active.is_(True),
            )
        )
        if legal_department is None:
            raise RuntimeError(
                f"Seed the active {settings.user_department_name} before seeding users"
            )
        users = [
            (("sample.admin@example.test", "diane.uwera@umurage.test"), "diane.uwera@example.test", "SAMPLE — Diane Uwera", ADMIN),
            (("assigned.staff@example.test", "aline.uwimana@umurage.test"), "aline.uwimana@example.test", "SAMPLE — Aline Uwimana", ASSIGNED_STAFF),
            (("supervisor@example.test", "jean.niyonzima@umurage.test"), "jean.niyonzima@example.test", "SAMPLE — Jean Claude Niyonzima", SUPERVISOR),
            (("director@example.test", "emmanuel.habimana@umurage.test"), "emmanuel.habimana@example.test", "SAMPLE — Emmanuel Habimana", DIRECTOR),
            (("commissioner@example.test", "claudine.mukamana@umurage.test"), "claudine.mukamana@example.test", "SAMPLE — Claudine Mukamana", COMMISSIONER),
            (("commissioner.general@example.test", "alice.ingabire@umurage.test"), "alice.ingabire@example.test", "SAMPLE — Alice Ingabire", COMMISSIONER_GENERAL),
        ]
        for legacy_emails, email, name, role in users:
            existing = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
            if existing is None:
                legacy = (await db.execute(select(User).where(User.email.in_(legacy_emails)))).scalars().first()
                if legacy is not None and legacy.is_sample:
                    # Migrate only known local test identities; never rename a real user.
                    legacy.email = email
                    existing = legacy
            if existing is not None and existing.is_sample:
                existing.full_name = name
                existing.department_id = legal_department.id
                if not verify_password(LOCAL_TEST_PASSWORD, existing.password_hash):
                    existing.password_hash = hash_password(LOCAL_TEST_PASSWORD)
                    existing.token_version += 1
            if existing is None:
                db.add(
                    User(
                        email=email,
                        full_name=name,
                        password_hash=hash_password(LOCAL_TEST_PASSWORD),
                        role=role,
                        department_id=legal_department.id,
                        is_active=True,
                        is_sample=True,
                        token_version=0,
                    )
                )
        await db.commit()


if __name__ == "__main__":
    async def main() -> None:
        try:
            await seed()
        finally:
            # Close pooled SSL connections before asyncio.run() tears down its
            # Windows Proactor event loop.
            await engine.dispose()

    asyncio.run(main())
