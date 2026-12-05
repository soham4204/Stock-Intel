from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional
from pydantic import BaseModel
from app.core.database import get_db
from app.modules.instruments.models import Instrument
from app.modules.market_data.service import MarketDataService

router = APIRouter(prefix="/instruments", tags=["Instruments Master"])

class InstrumentItem(BaseModel):
    id: int
    symbol: str
    exchange: str
    company_name: Optional[str] = None
    sector: Optional[str] = None
    active: bool

@router.get("/list")
async def list_universe_instruments():
    """Fast, zero-DB list of all supported NSE instruments with cap tier and sector."""
    from app.integrations.brokers.yfinance_provider import YFinanceProvider
    items = await YFinanceProvider().get_instruments()
    return [
        {
            "symbol": i.symbol,
            "company_name": i.company_name,
            "sector": i.sector,
            "cap_tier": getattr(i, "cap_tier", "LARGE"),
        }
        for i in items
    ]

@router.get("", response_model=List[InstrumentItem])
async def list_instruments(
    q: Optional[str] = None,
    sector: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    # Ensure default core is registered
    market_svc = MarketDataService(db)
    core = await market_svc.provider.get_instruments()
    for item in core:
        await market_svc.get_or_create_instrument(item.symbol, item.exchange, item.sector)

    stmt = select(Instrument).where(Instrument.active == True)
    if q:
        stmt = stmt.where(Instrument.symbol.ilike(f"%{q}%"))
    if sector:
        stmt = stmt.where(Instrument.sector.ilike(f"%{sector}%"))

    res = await db.execute(stmt)
    records = res.scalars().all()
    return [
        InstrumentItem(
            id=r.id,
            symbol=r.symbol,
            exchange=r.exchange,
            company_name=r.company_name,
            sector=r.sector,
            active=r.active
        )
        for r in records
    ]

