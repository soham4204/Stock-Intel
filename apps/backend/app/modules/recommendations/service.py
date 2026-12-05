from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from app.modules.technical.indicators import TechnicalIndicatorsSnapshot
from app.integrations.brokers.base import CandleData

class RecommendationResult:
    def __init__(
        self,
        symbol: str,
        signal: str,
        setup_score: float,
        quality_score: float,
        entry_low: float,
        entry_high: float,
        stop_loss: float,
        target_1: float,
        target_2: float,
        risk_reward: float,
        confidence: float,
        horizon_days: int,
        reasons: List[str],
        data_quality: str = "VALID",
        model_version: str = "MTM-01-v1"
    ):
        self.symbol = symbol
        self.signal = signal
        self.setup_score = setup_score
        self.quality_score = quality_score
        self.entry_low = entry_low
        self.entry_high = entry_high
        self.stop_loss = stop_loss
        self.target_1 = target_1
        self.target_2 = target_2
        self.risk_reward = risk_reward
        self.confidence = confidence
        self.horizon_days = horizon_days
        self.reasons = reasons
        self.data_quality = data_quality
        self.model_version = model_version
        self.generated_at = datetime.utcnow()
        self.expires_at = datetime.utcnow() + timedelta(days=horizon_days)

class MTMStrategyService:
    """Multi-Timeframe Trend + Momentum Strategy (MTM-01) Engine."""

    @classmethod
    def evaluate(
        cls,
        symbol: str,
        tech: TechnicalIndicatorsSnapshot,
        candles: List[CandleData],
        horizon_days: int = 10
    ) -> RecommendationResult:
        reasons: List[str] = []
        score = 0.0

        # Factor 1: Trend (25% weight)
        trend_score = 0.0
        if tech.ema_50 and tech.close > tech.ema_50:
            trend_score += 15.0
            reasons.append(f"Price (INR {tech.close}) trades above EMA 50 (INR {tech.ema_50})")
        if tech.ema_50 and tech.ema_200 and tech.ema_50 > tech.ema_200:
            trend_score += 10.0
            reasons.append(f"Golden Trend: EMA 50 (INR {tech.ema_50}) > EMA 200 (INR {tech.ema_200})")
        elif tech.ema_50 and not tech.ema_200:
            trend_score += 5.0 # partial points if 200 data not yet matured
        score += trend_score

        # Factor 2: Momentum - RSI (20% weight)
        momentum_score = 0.0
        if tech.rsi_14 is not None:
            if 50.0 <= tech.rsi_14 <= 70.0:
                momentum_score = 20.0
                reasons.append(f"RSI 14 at {tech.rsi_14} shows optimal bullish momentum without being overbought")
            elif 45.0 <= tech.rsi_14 < 50.0:
                momentum_score = 10.0
                reasons.append(f"RSI 14 at {tech.rsi_14} recovering toward bullish territory")
            elif tech.rsi_14 > 70.0:
                momentum_score = 5.0
                reasons.append(f"RSI 14 at {tech.rsi_14} in overbought zone (caution)")
        score += momentum_score

        # Factor 3: Momentum Confirmation - MACD (20% weight)
        macd_score = 0.0
        if tech.macd is not None and tech.macd_signal is not None:
            if tech.macd > tech.macd_signal:
                macd_score += 12.0
                reasons.append("MACD line above signal line (bullish crossover)")
            if tech.macd_histogram is not None and tech.macd_histogram > 0:
                macd_score += 8.0
                reasons.append("MACD histogram expanding positively")
        score += macd_score

        # Factor 4: Trend Strength - ADX (10% weight)
        adx_score = 0.0
        if tech.adx_14 is not None and tech.adx_14 >= 20.0:
            adx_score = 10.0
            reasons.append(f"ADX at {tech.adx_14} confirms active trend strength")
        elif tech.adx_14 is not None:
            adx_score = 4.0
        score += adx_score

        # Factor 5: Volume Confirmation (15% weight)
        vol_score = 0.0
        if tech.volume_ratio is not None and tech.volume_ratio >= 1.0:
            vol_score = 15.0
            reasons.append(f"Volume is {tech.volume_ratio}x its 20-day moving average (institutional participation)")
        elif tech.volume_ratio is not None and tech.volume_ratio >= 0.8:
            vol_score = 8.0
        score += vol_score

        # Factor 6: Volatility & ATR suitability (10% weight)
        volat_score = 10.0
        atr = tech.atr_14 if tech.atr_14 and tech.atr_14 > 0 else (tech.close * 0.02)
        score += volat_score

        # Base entry / stop loss / target calculation
        entry_price = tech.close
        entry_low = round(entry_price * 0.995, 2)
        entry_high = round(entry_price * 1.005, 2)

        # Stop-loss calculation: SL = Entry - (2.0 * ATR14)
        risk_distance = round(2.0 * atr, 2)
        stop_loss = round(entry_low - risk_distance, 2)

        # Minimum stop loss integrity check
        if stop_loss <= 0 or (stop_loss >= entry_low):
            stop_loss = round(entry_low * 0.95, 2)
            risk_distance = round(entry_high - stop_loss, 2)
        else:
            risk_distance = round(entry_high - stop_loss, 2)

        # Target calculation (1:2 and 1:3 risk reward anchored to entry_high)
        target_1 = round(entry_high + (2.0 * risk_distance), 2)
        target_2 = round(entry_high + (3.0 * risk_distance), 2)
        risk_reward = 2.0

        # Hard validation gates per Section 7.4
        final_score = round(score, 1)
        if final_score >= 80.0:
            signal = "BUY"
        elif final_score >= 60.0:
            signal = "WATCH"
        else:
            signal = "REJECT"

        confidence = round(min(0.95, final_score / 100.0), 2)

        return RecommendationResult(
            symbol=symbol,
            signal=signal,
            setup_score=final_score,
            quality_score=75.0, # Baseline placeholder for Phase 1 fundamental score
            entry_low=entry_low,
            entry_high=entry_high,
            stop_loss=stop_loss,
            target_1=target_1,
            target_2=target_2,
            risk_reward=risk_reward,
            confidence=confidence,
            horizon_days=horizon_days,
            reasons=reasons,
            data_quality="VALID",
            model_version="MTM-01-v1"
        )

