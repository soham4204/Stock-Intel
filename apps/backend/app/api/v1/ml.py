from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Dict, Any
from app.core.database import get_db
from app.integrations.brokers.yfinance_provider import YFinanceProvider
from app.modules.market_data.service import MarketDataService
from app.modules.ml.feature_pipeline import FeaturePipeline
from app.modules.ml.regime_classifier import MarketRegimeEngine, MarketRegimeResult
from app.modules.ml.ranker import MLRankerEngine, MLRankingPrediction
from app.modules.ml.review import record_predictions, resolve_predictions, review_summary

router = APIRouter(prefix="/ml", tags=["Machine Learning"])

@router.get("/regime", response_model=MarketRegimeResult)
async def get_market_regime(benchmark_symbol: str = "^NSEI"):
    candles = await MarketDataService.fetch_candles_cached(YFinanceProvider(), benchmark_symbol, timeframe="1d", period="1y")
    return MarketRegimeEngine.evaluate_regime(candles)

@router.get("/rank/{symbol}", response_model=MLRankingPrediction)
async def get_stock_ml_rank(symbol: str):
    candles = await MarketDataService.fetch_candles_cached(YFinanceProvider(), symbol, timeframe="1d", period="1y")
    features = FeaturePipeline.extract_features(candles)
    if not features:
        raise HTTPException(status_code=400, detail=f"Insufficient candles to generate features for {symbol}")
    return MLRankerEngine.predict_rank(symbol, features)


@router.get("/review")
async def get_prediction_review(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    """Live scorecard. A row resolves only after 10 later daily sessions."""
    return await review_summary(db)


@router.post("/review/run")
async def run_prediction_review(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    logged = await record_predictions(db)
    resolved = await resolve_predictions(db)
    summary = await review_summary(db)
    summary["logged_now"] = logged
    summary["resolved_now"] = resolved
    return summary

