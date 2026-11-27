"""Database connection and session management."""
from contextlib import asynccontextmanager
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from app.core.config import get_settings
from app.models import Base

settings = get_settings()

# Create async engine
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    future=True,
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {},
)

# Session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def init_db() -> None:
    """Initialize database tables."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Initialize default schedule config if not exists
    await init_default_schedule()


async def init_default_schedule() -> None:
    """Initialize default schedule configuration."""
    from app.models import ScheduleConfig
    from sqlalchemy import select

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(ScheduleConfig).where(ScheduleConfig.id == 1))
        config = result.scalar_one_or_none()

        if not config:
            config = ScheduleConfig(
                id=1,
                morning_slot=settings.DEFAULT_MORNING_SLOT,
                afternoon_slot=settings.DEFAULT_AFTERNOON_SLOT,
                timezone=settings.TIMEZONE,
            )
            session.add(config)
            await session.commit()


async def close_db() -> None:
    """Close database connections."""
    await engine.dispose()


@asynccontextmanager
async def get_db() -> AsyncSession:
    """Get database session context manager."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# Dependency for FastAPI
async def get_db_session() -> AsyncSession:
    """FastAPI dependency for database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()