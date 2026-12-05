from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from pydantic import BaseModel
from app.core.database import get_db
from app.modules.market_data.service import MarketDataService
from app.modules.backtesting.engine import BacktestEngine, BacktestMetrics

router = APIRouter(prefix="/backtests", tags=["Backtesting"])

class BacktestRequest(BaseModel):
    symbol: str
    period: str = "2y"
    initial_capital: float = 100000.0
    risk_per_trade_pct: float = 0.005 # 0.5%
    slippage_pct: float = 0.001       # 0.1%
    brokerage_pct: float = 0.0003     # 0.03%

@router.post("/run", response_model=BacktestMetrics)
async def run_backtest(payload: BacktestRequest, db: AsyncSession = Depends(get_db)):
    market_svc = MarketDataService(db)
    try:
        candles = await market_svc.sync_candles(payload.symbol, timeframe="1d", period=payload.period)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Market data fetch failed: {str(e)}")

    if len(candles) < 60:
        raise HTTPException(status_code=400, detail=f"Insufficient candle history ({len(candles)})")

    engine = BacktestEngine(
        initial_capital=payload.initial_capital,
        risk_per_trade_pct=payload.risk_per_trade_pct,
        slippage_pct=payload.slippage_pct,
        brokerage_pct=payload.brokerage_pct
    )

    try:
        metrics = engine.run(payload.symbol, candles)
        return metrics
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Backtest error: {str(e)}")

