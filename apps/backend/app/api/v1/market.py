from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from app.core.database import get_db
from app.modules.market_data.service import MarketDataService
from app.modules.market_data.models import MarketCandle
from app.integrations.brokers.base import CandleData, QuoteData
from app.core.exceptions import DataValidationError

router = APIRouter(prefix="/market", tags=["Market Data"])

@router.get("/indices")
async def get_market_indices(db: AsyncSession = Depends(get_db)):
    """Fetch live Indian market benchmark indices quotes (NIFTY 50, BANK NIFTY, INDIA VIX, SENSEX)."""
    service = MarketDataService(db)
    indices = [
        {"name": "NIFTY 50", "symbol": "^NSEI"},
        {"name": "BANK NIFTY", "symbol": "^NSEBANK"},
        {"name": "INDIA VIX", "symbol": "^INDIAVIX"},
        {"name": "SENSEX", "symbol": "^BSESN"},
    ]
    results = []
    for item in indices:
        try:
            quote = await service.get_latest_quote(item["symbol"])
            results.append({
                "name": item["name"],
                "symbol": item["symbol"],
                "price": quote.ltp,
                "change": round(quote.ltp - quote.close, 2),
                "change_percent": quote.change_percent
            })
        except Exception:
            # Fallback if specific index temporarily unresolvable
            results.append({
                "name": item["name"],
                "symbol": item["symbol"],
                "price": 0.0,
                "change": 0.0,
                "change_percent": 0.0
            })
    return results

@router.get("/quote/{symbol}", response_model=QuoteData)
async def get_quote(symbol: str, db: AsyncSession = Depends(get_db)):
    service = MarketDataService(db)
    try:
        return await service.get_latest_quote(symbol)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/candles/{symbol}", response_model=List[CandleData])
async def get_candles(
    symbol: str,
    timeframe: str = Query("1d", pattern="^(1d|1wk|1mo|1h|15m|5m|1m)$"),
    period: str = Query("1y", pattern="^(1d|5d|7d|60d|1mo|3mo|6mo|1y|2y|5y|max)$"),
    db: AsyncSession = Depends(get_db)
):
    service = MarketDataService(db)
    try:
        return await service.sync_candles(symbol, timeframe=timeframe, period=period)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/overlays/{symbol}")
async def get_chart_overlays(
    symbol: str,
    timeframe: str = Query("1d", pattern="^(1d|1wk|1mo|1h|15m|5m|1m)$"),
    period: str = Query("1y", pattern="^(1d|5d|7d|60d|1mo|3mo|6mo|1y|2y|5y|max)$"),
):
    """Return aligned EMA 20/50/200 and intraday VWAP series for charting."""
    import numpy as np
    from app.integrations.brokers.yfinance_provider import YFinanceProvider
    from app.modules.technical.calculations import calculate_ema

    try:
        candles = await MarketDataService.fetch_candles_cached(
            YFinanceProvider(), symbol, timeframe=timeframe, period=period
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    ordered = sorted(candles, key=lambda c: c.timestamp)
    if not ordered:
        return {"ema_20": [], "ema_50": [], "ema_200": [], "vwap": []}

    closes = np.array([c.close for c in ordered], dtype=np.float64)
    ema20 = calculate_ema(closes, 20)
    ema50 = calculate_ema(closes, 50)
    ema200 = calculate_ema(closes, 200) if len(ordered) >= 200 else np.full_like(closes, np.nan)

    def _series(arr: np.ndarray):
        out = []
        for c, val in zip(ordered, arr):
            if np.isfinite(val):
                out.append({"timestamp": c.timestamp.isoformat(), "value": round(float(val), 2)})
        return out

    vwap_out = []
    if timeframe in ("1m", "5m", "15m", "1h"):
        cur_day = None
        cum_pv = 0.0
        cum_v = 0.0
        for c in ordered:
            day = c.timestamp.date()
            if day != cur_day:
                cur_day = day
                cum_pv = 0.0
                cum_v = 0.0
            typical = (c.high + c.low + c.close) / 3.0
            vol = max(float(c.volume), 1.0)
            cum_pv += typical * vol
            cum_v += vol
            vwap_out.append({"timestamp": c.timestamp.isoformat(), "value": round(cum_pv / cum_v, 2)})

    return {
        "ema_20": _series(ema20),
        "ema_50": _series(ema50),
        "ema_200": _series(ema200),
        "vwap": vwap_out,
    }

