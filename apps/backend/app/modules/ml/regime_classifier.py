from typing import Dict, Any, List
from pydantic import BaseModel
import numpy as np
from app.integrations.brokers.base import CandleData
from app.modules.technical.calculations import calculate_ema, calculate_adx, calculate_atr

class MarketRegimeResult(BaseModel):
    regime: str  # BULLISH_TREND, BEARISH_TREND, HIGH_VOLATILITY, RANGEBOUND
    confidence: float
    volatility_score: float # ATR percentage
    trend_score: float      # Score from -100 to +100
    recommendation: str

class MarketRegimeEngine:
    """Classifies current market regime using trend strength and volatility clustering."""

    @classmethod
    def evaluate_regime(cls, benchmark_candles: List[CandleData]) -> MarketRegimeResult:
        if not benchmark_candles or len(benchmark_candles) < 30:
            return MarketRegimeResult(
                regime="RANGEBOUND",
                confidence=0.5,
                volatility_score=1.5,
                trend_score=0.0,
                recommendation="Neutral market. Favor conservative position sizing."
            )

        closes = np.array([c.close for c in benchmark_candles], dtype=np.float64)
        highs = np.array([c.high for c in benchmark_candles], dtype=np.float64)
        lows = np.array([c.low for c in benchmark_candles], dtype=np.float64)

        n = len(closes)
        ema_20 = calculate_ema(closes, 20)
        ema_50 = calculate_ema(closes, 50)
        adx_14 = calculate_adx(highs, lows, closes, 14)
        atr_14 = calculate_atr(highs, lows, closes, 14)

        curr_close = closes[-1]
        curr_ema20 = ema_20[-1] if not np.isnan(ema_20[-1]) else curr_close
        curr_ema50 = ema_50[-1] if not np.isnan(ema_50[-1]) else curr_close
        curr_adx = adx_14[-1] if not np.isnan(adx_14[-1]) else 18.0
        curr_atr = atr_14[-1] if not np.isnan(atr_14[-1]) else (curr_close * 0.015)

        atr_pct = round((curr_atr / curr_close) * 100.0, 2)

        # Trend score calculation
        trend_score = 0.0
        if curr_close > curr_ema20:
            trend_score += 40.0
        else:
            trend_score -= 40.0

        if curr_close > curr_ema50:
            trend_score += 30.0
        else:
            trend_score -= 30.0

        if curr_ema20 > curr_ema50:
            trend_score += 30.0
        else:
            trend_score -= 30.0

        # Classification rules
        if atr_pct > 2.5:
            regime = "HIGH_VOLATILITY"
            rec = "High market volatility detected. Reduce position size by 50% and widen stops."
            conf = 0.85
        elif trend_score >= 50.0 and curr_adx >= 20.0:
            regime = "BULLISH_TREND"
            rec = "Strong bullish regime. Momentum and breakout swing setups have optimal follow-through."
            conf = 0.90
        elif trend_score <= -50.0 and curr_adx >= 20.0:
            regime = "BEARISH_TREND"
            rec = "Bearish regime. Restrict long swing entries to exceptional high-quality setups only."
            conf = 0.88
        else:
            regime = "RANGEBOUND"
            rec = "Sideways consolidation. Favor pullback entries near support over breakouts."
            conf = 0.70

        return MarketRegimeResult(
            regime=regime,
            confidence=conf,
            volatility_score=atr_pct,
            trend_score=round(trend_score, 1),
            recommendation=rec
        )

