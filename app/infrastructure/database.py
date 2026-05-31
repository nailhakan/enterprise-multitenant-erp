import contextvars
from typing import AsyncGenerator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine
)
from app.domain.entities.base import Base
from app.config import settings

# Thread/Async-safe context variable to store the schema of the active tenant
tenant_context: contextvars.ContextVar[str] = contextvars.ContextVar("tenant_context", default="public")

# Create Async Engine with production-tuned pool settings
engine = create_async_engine(
    settings.database_url,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_timeout=settings.DB_POOL_TIMEOUT,
    pool_pre_ping=True,  # Automatically verify connections before checking out
    echo=False          # Turn on SQL logging if debugging
)

# Shared async sessionmaker
async_session_factory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False
)

async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency injection provider for database sessions.
    Automatically sets the PostgreSQL search_path to isolate operations
    in the active tenant's schema, falling back to public.
    """
    tenant_schema = tenant_context.get()
    
    async with async_session_factory() as session:
        # Crucial for Schema-per-Tenant model:
        # Every database query in this request will prioritize the tenant's schema,
        # then fall back to the public schema for shared tables.
        # This keeps tenant specific queries cleanly targeted without qualifying every table.
        await session.execute(text(f"SET search_path TO {tenant_schema}, public"))
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

async def init_global_database():
    """Creates the public schemas and global tables if they do not exist."""
    async with engine.begin() as conn:
        # Filter metadata to select only public-schema tables
        global_tables = [
            table for table in Base.metadata.sorted_tables 
            if table.schema == "public"
        ]
        await conn.run_sync(lambda sync_conn: Base.metadata.create_all(sync_conn, tables=global_tables))

