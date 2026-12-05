import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    FRONTEND_URL: Optional[str] = None
    CORS_ORIGINS: Optional[str] = None

    # Database. Tests override this with SQLite. Runtime uses Neon via .env.
    DATABASE_URL: str = "sqlite+aiosqlite:///./stock_intelligence.db"
    GROQ_API_KEY: Optional[str] = None
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "stock_intelligence"
    POSTGRES_PORT: int = 5432

    # Market Data
    DEFAULT_MARKET_DATA_PROVIDER: str = "yfinance"
    KITE_API_KEY: Optional[str] = None
    KITE_API_SECRET: Optional[str] = None
    KITE_ACCESS_TOKEN: Optional[str] = None

    UPSTOX_API_KEY: Optional[str] = None
    UPSTOX_API_SECRET: Optional[str] = None
    UPSTOX_REDIRECT_URI: Optional[str] = None

    # Angel One SmartAPI
    ANGEL_API_KEY: Optional[str] = None
    ANGEL_CLIENT_ID: Optional[str] = None
    ANGEL_PASSWORD: Optional[str] = None
    ANGEL_TOTP_SECRET: Optional[str] = None

    # Risk Management Defaults
    DEFAULT_PORTFOLIO_EQUITY: float = 100000.0
    RISK_PER_TRADE_PCT: float = 0.005  # 0.5% risk
    MAX_CONCURRENT_POSITIONS: int = 5
    MAX_SECTOR_EXPOSURE_PCT: float = 0.25
    MIN_RISK_REWARD_RATIO: float = 2.0
    DAILY_LOSS_LIMIT_PCT: float = 0.02  # 2%

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

def normalize_database_url(url: str) -> str:
    """asyncpg does not accept libpq query params such as channel_binding."""
    raw = (url or "").strip()
    if raw.startswith("postgres://"):
        raw = "postgresql+asyncpg://" + raw[len("postgres://"):]
    elif raw.startswith("postgresql://") and "+asyncpg" not in raw.split("://", 1)[0]:
        raw = "postgresql+asyncpg://" + raw[len("postgresql://"):]
    if "+asyncpg" in raw and "?" in raw:
        raw = raw.split("?", 1)[0]
    return raw

settings = Settings()
settings.DATABASE_URL = normalize_database_url(settings.DATABASE_URL)

