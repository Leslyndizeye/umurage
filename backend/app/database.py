from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings


class Base(DeclarativeBase):
    pass


# Keep database waits bounded in deployed instances. In serverless deployments,
# a saturated or stale asyncpg pool otherwise uses SQLAlchemy's 30 second
# checkout timeout, leaving login and /auth/me requests appearing to hang.
engine = create_async_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=3,
    max_overflow=2,
    pool_timeout=8,
    pool_recycle=300,
    connect_args={"timeout": 12, "command_timeout": 20},
)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
