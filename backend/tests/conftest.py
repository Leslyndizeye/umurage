from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.authentication import models as authentication_models
from app.departments import models as department_models
from app.users import models as user_models
from app.main import app


engine = create_async_engine(
    "sqlite+aiosqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


@pytest_asyncio.fixture(autouse=True)
async def database() -> AsyncGenerator[None, None]:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    # Tests use the same configurable catalogue as the application rather than
    # relying on legacy free-text request labels.
    from app.cases.models import LegalRequestType, LegalWorkCategory, TaxRegime, TaxType
    from app.seeds.legal_catalogue import CATEGORIES, ORG, TAXES, code_for
    from app.departments.models import Department
    async with TestingSessionLocal() as session:
        units = {}
        for code, name, unit_type, parent_code in ORG:
            unit = Department(name=name, code=code, is_active=True, is_sample=False, unit_type=unit_type, verification_status="AWAITING_CONFIRMATION")
            session.add(unit)
            units[code] = unit
            await session.flush()
            if parent_code:
                unit.parent_id = units[parent_code].id
        for code, (name, types) in CATEGORIES.items():
            session.add(LegalWorkCategory(code=code, name=name, is_active=True, is_other=(code == "OTHER"), verification_status="PROPOSED_TAXONOMY"))
            for type_name in types:
                session.add(LegalRequestType(code=f"{code}_{code_for(type_name)}"[:100], category_code=code, name=type_name, is_active=True, is_other=(type_name == "Other Legal Matter")))
        for code, (name, types) in TAXES.items():
            session.add(TaxRegime(code=code, name=name, is_active=True))
            for type_name in types:
                session.add(TaxType(code=f"{code}_{code_for(type_name)}"[:100], regime_code=code, name=type_name, is_active=True))
        await session.commit()
    yield
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)


async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
    async with TestingSessionLocal() as session:
        yield session


# `main.app` is wrapped in CORS middleware to ensure generated 500 responses
# retain CORS headers. The FastAPI instance remains the dependency override
# target while ASGITransport continues to exercise the outer middleware.
app.app.dependency_overrides[get_db] = override_get_db


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    async with TestingSessionLocal() as session:
        yield session
