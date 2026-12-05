from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from app.config import settings
from app.core.logging import logger

class Base(DeclarativeBase):
    pass

# Ensure all domain models are imported immediately at module load time
# so that SQLAlchemy's class registry resolves cross-model relationships (e.g. Instrument <-> Recommendation)
import app.modules.instruments.models
import app.modules.market_data.models
import app.modules.recommendations.models
import app.modules.paper_trading.models
import app.modules.ml.models

def _engine_kwargs(url: str) -> dict:
    if url.startswith("sqlite"):
        return {"echo": False, "future": True, "pool_pre_ping": True}
    # Neon transaction pooler rejects asyncpg prepared-statement caches.
    return {
        "echo": False,
        "future": True,
        "pool_pre_ping": True,
        "pool_size": 8,
        "max_overflow": 7,
        "pool_recycle": 240,
        "pool_timeout": 30,
        "connect_args": {
            "statement_cache_size": 0,
            "prepared_statement_cache_size": 0,
            "ssl": "require",
        },
    }

engine = create_async_engine(settings.DATABASE_URL, **_engine_kwargs(settings.DATABASE_URL))

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception as e:
            await session.rollback()
            raise e
        finally:
            await session.close()

async def init_db() -> None:
    logger.info("Initializing database tables...")
    # Import all models to ensure registry is fully resolved
    import app.modules.instruments.models
    import app.modules.market_data.models
    import app.modules.recommendations.models
    import app.modules.paper_trading.models
    import app.modules.ml.models

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables initialized successfully.")

