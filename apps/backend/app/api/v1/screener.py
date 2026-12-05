from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from app.core.database import get_db
from app.modules.screener.service import ScreenerService

router = APIRouter(prefix="/screener", tags=["Screener"])

class ScreenerRequest(BaseModel):
    symbols: Optional[List[str]] = None
    strategy: str = "swing_momentum"
    min_price: float = 50.0
    min_setup_score: float = 60.0
    portfolio_equity: float = 100000.0
    sectors: Optional[List[str]] = None
    signal_filter: Optional[str] = None
    cap_tier: Optional[str] = "LARGE"

@router.post("/run")
async def run_screener(payload: ScreenerRequest, db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    service = ScreenerService(db)
    try:
        results = await service.screen_universe(
            symbols=payload.symbols,
            strategy=payload.strategy,
            min_price=payload.min_price,
            min_setup_score=payload.min_setup_score,
            portfolio_equity=payload.portfolio_equity,
            sectors=payload.sectors,
            signal_filter=payload.signal_filter,
            cap_tier=payload.cap_tier,
        )
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

