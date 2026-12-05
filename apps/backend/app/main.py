from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.core.database import init_db
from app.core.logging import logger
from app.api.v1.router import api_router
from app.integrations.brokers.angel_provider import AngelOneProvider
from app.integrations.brokers.yfinance_provider import YFinanceProvider
from app.modules.instruments.service import get_curated_100_symbols
from app.modules.market_data.router import CompositeMarketDataRouter
from app.scheduler.pipeline import init_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Indian Stock Intelligence Platform backend...")
    # Initialize database tables
    try:
        await init_db()
    except Exception as e:
        logger.error(f"Error during database initialization: {e}")

    # Initialize scheduler
    try:
        init_scheduler()
    except Exception as e:
        logger.warning(f"Error initializing scheduler: {e}")

    # Initialize composite market data router & live WebSocket v2 stream
    market_router = CompositeMarketDataRouter(
        primary=AngelOneProvider(),
        fallback=YFinanceProvider(),
    )
    try:
        await market_router.initialize()
        universe = (await get_curated_100_symbols()) + ["^NSEI", "^NSEBANK", "^INDIAVIX"]
        await market_router.start_live_stream(universe)
    except Exception as e:
        logger.warning(f"Live market stream initialization skipped/failed: {e}")

    app.state.market_router = market_router
    yield
    try:
        await market_router.shutdown()
    except Exception as e:
        logger.warning(f"Error shutting down market router: {e}")
    logger.info("Shutting down Indian Stock Intelligence Platform backend...")

app = FastAPI(
    title="Indian Stock Intelligence Platform",
    description="Quantitative swing-trading decision support and paper trading engine for NSE/BSE equities.",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for Next.js frontend
_cors_origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]
if settings.FRONTEND_URL:
    _cors_origins.append(settings.FRONTEND_URL.rstrip("/"))
if settings.CORS_ORIGINS:
    _cors_origins.extend(
        o.strip().rstrip("/") for o in settings.CORS_ORIGINS.split(",") if o.strip()
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)

@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "market": "NSE/BSE",
        "service": "Stock Intelligence Platform"
    }

