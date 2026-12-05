"""Session playbook for delayed 5-minute bars. This is not a trained model."""

from typing import List

import numpy as np

from app.integrations.brokers.base import CandleData
from app.modules.recommendations.service import RecommendationResult
from app.modules.technical.calculations import calculate_atr, calculate_ema


class IntradayPlaybook:
    @classmethod
    def evaluate(cls, symbol: str, candles: List[CandleData]) -> RecommendationResult:
        ordered = sorted(candles, key=lambda c: c.timestamp)
        if len(ordered) < 20:
            return cls._result(symbol, "WAIT", 0.0, ordered[-1].close if ordered else 0.0, ["Not enough 5-minute bars for a session read."])

        session_day = ordered[-1].timestamp.date()
        session = [c for c in ordered if c.timestamp.date() == session_day]
        if len(session) < 4:
            session = ordered[-15:]

        closes = np.array([c.close for c in ordered], dtype=np.float64)
        highs = np.array([c.high for c in ordered], dtype=np.float64)
        lows = np.array([c.low for c in ordered], dtype=np.float64)
        volumes = np.array([float(c.volume) for c in ordered], dtype=np.float64)
        ema_fast = calculate_ema(closes, 9)
        ema_slow = calculate_ema(closes, 21)
        atr = calculate_atr(highs, lows, closes, 14)

        typical = np.array([(c.high + c.low + c.close) / 3.0 for c in session], dtype=np.float64)
        vol = np.array([max(float(c.volume), 1.0) for c in session], dtype=np.float64)
        vwap = float((typical * vol).sum() / vol.sum())
        opening = session[:3]
        or_high = max(c.high for c in opening)
        or_low = min(c.low for c in opening)
        last = session[-1]
        atr_now = float(atr[-1]) if np.isfinite(atr[-1]) else last.close * 0.004
        same_minute_volume = volumes[-len(session):]
        baseline = float(np.median(volumes[:-len(session)])) if len(volumes) > len(session) else float(np.median(volumes))
        rel_volume = (float(same_minute_volume[-1]) / baseline) if baseline else 1.0

        reasons = [
            f"Session VWAP INR {vwap:.2f}",
            f"Opening range INR {or_low:.2f} - {or_high:.2f}",
            f"Relative volume {rel_volume:.2f}x",
            "Delayed Yahoo 5-minute bars. Flat by 15:15 IST.",
        ]
        score = 15.0
        above_vwap = last.close > vwap
        broke_high = last.close > or_high
        trend_up = ema_fast[-1] > ema_slow[-1]
        if above_vwap:
            score += 25.0
        if broke_high:
            score += 20.0
        if trend_up:
            score += 20.0
        if rel_volume >= 1.2:
            score += 15.0
        elif rel_volume >= 0.9:
            score += 8.0
        if last.close > last.open:
            score += 5.0

        score = round(min(100.0, max(0.0, score)), 1)
        if score >= 65.0 and above_vwap:
            signal = "BUY"
            reasons.insert(0, "Price is above VWAP and opening-range high with a rising 5-minute EMA stack.")
        elif score >= 50.0 and above_vwap:
            signal = "WATCH"
            reasons.insert(0, "Price is holding above VWAP; watch for opening-range breakout with volume.")
        elif last.close < vwap and last.close < or_low:
            signal = "AVOID"
            reasons.insert(0, "Price is below VWAP and the opening-range low.")
        else:
            signal = "WAIT"

        stop = min(or_low, last.close - atr_now)
        if stop >= last.close:
            stop = last.close * 0.995
        risk = last.close - stop
        target = last.close + risk * 1.5
        target_2 = last.close + risk * 2.0
        return RecommendationResult(
            symbol=symbol,
            signal=signal,
            setup_score=score,
            quality_score=0.0,
            entry_low=round(last.close * 0.999, 2),
            entry_high=round(last.close * 1.002, 2),
            stop_loss=round(stop, 2),
            target_1=round(target, 2),
            target_2=round(target_2, 2),
            risk_reward=1.5,
            confidence=0.45 if signal == "BUY" else 0.3,
            horizon_days=1,
            reasons=reasons,
            model_version="INTRADAY-01",
        )

    @classmethod
    def _result(cls, symbol: str, signal: str, score: float, price: float, reasons: List[str]) -> RecommendationResult:
        return RecommendationResult(
            symbol=symbol,
            signal=signal,
            setup_score=score,
            quality_score=0.0,
            entry_low=round(price, 2),
            entry_high=round(price, 2),
            stop_loss=round(price * 0.995, 2),
            target_1=round(price * 1.01, 2),
            target_2=round(price * 1.015, 2),
            risk_reward=1.5,
            confidence=0.2,
            horizon_days=1,
            reasons=reasons,
            model_version="INTRADAY-01",
        )
