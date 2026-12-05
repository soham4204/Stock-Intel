from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Dict, Any, Optional
from app.core.database import get_db
from app.modules.market_data.service import MarketDataService
from app.modules.technical.indicators import TechnicalEngine
from app.modules.recommendations.service import MTMStrategyService, RecommendationResult
from app.modules.recommendations.intraday import IntradayPlaybook
from app.modules.recommendations.models import Recommendation
from app.modules.risk.position_sizing import RiskEngine
from app.config import settings

router = APIRouter(prefix="/recommendations", tags=["Recommendations"])

@router.get("/analyze/{symbol}")
async def analyze_and_recommend(
    symbol: str,
    horizon_days: int = 10,
    portfolio_equity: float = settings.DEFAULT_PORTFOLIO_EQUITY,
    mode: str = "swing",
    timeframe: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    market_service = MarketDataService(db)
    intraday = mode == "intraday"

    # Determine candle granularity based on requested mode & timeframe
    if timeframe:
        tf = timeframe
        period = "5d" if tf in ("1m", "5m", "15m") else "60d" if tf == "1h" else "2y"
    else:
        tf = "5m" if intraday else "1d"
        period = "5d" if intraday else "2y"

    # 1. Fetch & sync market candles
    try:
        candles = await market_service.sync_candles(symbol, timeframe=tf, period=period)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Market data error for {symbol}: {str(e)}")

    if len(candles) < 30:
        raise HTTPException(status_code=400, detail=f"Insufficient candles ({len(candles)}) for {symbol}")

    # 2. Compute Indicators
    tech = TechnicalEngine.compute(candles)
    if not tech:
        raise HTTPException(status_code=500, detail=f"Failed to calculate indicators for {symbol}")

    # 3. Swing model or the session playbook
    if intraday:
        rec = IntradayPlaybook.evaluate(symbol, candles)
    else:
        rec = MTMStrategyService.evaluate(
            symbol=symbol,
            tech=tech,
            candles=candles,
            horizon_days=horizon_days
        )

    # 4. Position Sizing via Risk Engine (anchored to actual reference close)
    pos_risk = RiskEngine.calculate_position(
        equity=portfolio_equity,
        entry_price=tech.close,
        stop_loss=rec.stop_loss,
        target_price=rec.target_1,
        target_2=rec.target_2,
        risk_fraction=settings.RISK_PER_TRADE_PCT,
        min_risk_reward=1.2 if intraday else settings.MIN_RISK_REWARD_RATIO
    )

    # 5. Persist immutable recommendation record
    inst = await market_service.get_or_create_instrument(symbol)
    rec_record = Recommendation(
        instrument_id=inst.id,
        generated_at=rec.generated_at,
        strategy=rec.model_version,
        horizon_days=rec.horizon_days,
        signal=rec.signal,
        setup_score=rec.setup_score,
        quality_score=rec.quality_score,
        entry_low=rec.entry_low,
        entry_high=rec.entry_high,
        stop_loss=rec.stop_loss,
        target_1=rec.target_1,
        target_2=rec.target_2,
        risk_reward=rec.risk_reward,
        confidence=rec.confidence,
        data_quality=rec.data_quality,
        model_version=rec.model_version,
        expires_at=rec.expires_at,
        evidence={
            "reasons": rec.reasons,
            "technical_indicators": {
                "rsi_14": tech.rsi_14,
                "ema_20": tech.ema_20,
                "ema_50": tech.ema_50,
                "ema_200": tech.ema_200,
                "adx_14": tech.adx_14,
                "atr_14": tech.atr_14,
                "macd": tech.macd,
                "volume_ratio": tech.volume_ratio
            },
            "risk_engine": pos_risk.model_dump()
        }
    )
    db.add(rec_record)
    await db.commit()

    return {
        "id": rec_record.id,
        "symbol": inst.symbol,
        "signal": rec.signal,
        "setup_score": rec.setup_score,
        "quality_score": rec.quality_score,
        "confidence": rec.confidence,
        "horizon_days": rec.horizon_days,
        "price_levels": {
            "current_price": tech.close,
            "entry": {"low": rec.entry_low, "high": rec.entry_high},
            "stop_loss": rec.stop_loss,
            "targets": [rec.target_1, rec.target_2],
            "risk_reward": rec.risk_reward
        },
        "risk_management": {
            "allowed": pos_risk.allowed,
            "portfolio_equity": pos_risk.portfolio_equity,
            "max_risk_budget": pos_risk.max_risk_budget,
            "risk_fraction_pct": pos_risk.risk_fraction_pct,
            "risk_per_share": pos_risk.risk_per_share,
            "suggested_quantity": pos_risk.quantity,
            "capital_required": pos_risk.capital_required,
            "risk_amount": pos_risk.risk_amount,
            "reward_to_risk_ratio": pos_risk.reward_to_risk_ratio,
            "rejection_reason": pos_risk.rejection_reason,
            "statutory_charges": pos_risk.statutory_charges.model_dump() if pos_risk.statutory_charges else None,
            "gtt_oco_plans": [p.model_dump() for p in pos_risk.gtt_oco_plans] if pos_risk.gtt_oco_plans else [],
            "broker_order_ticket": {
                "exchange": "NSE",
                "product": "CNC (Delivery)",
                "order_type": "LIMIT",
                "limit_price": tech.close,
                "quantity": pos_risk.quantity,
                "entry_range": f"INR {rec.entry_low} - {rec.entry_high}"
            }
        },
        "technical_evidence": {
            "ema_20": tech.ema_20,
            "ema_50": tech.ema_50,
            "ema_200": tech.ema_200,
            "rsi_14": tech.rsi_14,
            "adx_14": tech.adx_14,
            "atr_14": tech.atr_14,
            "macd": tech.macd,
            "volume_ratio": tech.volume_ratio
        },
        "reasons": rec.reasons,
        "generated_at": rec.generated_at.isoformat(),
        "expires_at": rec.expires_at.isoformat()
    }

