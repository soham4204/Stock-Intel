from datetime import datetime, timedelta
import pytest
from app.integrations.brokers.base import CandleData
from app.modules.technical.indicators import TechnicalEngine
from app.modules.recommendations.service import MTMStrategyService

def test_mtm_strategy_evaluation():
    # Build a simulated 60-day bullish trend series
    base_time = datetime(2026, 1, 1)
    candles = []
    price = 1000.0

    for i in range(60):
        ts = base_time + timedelta(days=i)
        # Steady uptrend with volume
        price += 5.0
        c = CandleData(
            timestamp=ts,
            open=price - 2.0,
            high=price + 4.0,
            low=price - 3.0,
            close=price,
            volume=500000 + (i * 10000)
        )
        candles.append(c)

    tech = TechnicalEngine.compute(candles)
    assert tech is not None
    assert tech.close == candles[-1].close
    assert tech.ema_20 is not None
    assert tech.ema_50 is not None
    assert tech.close > tech.ema_50

    rec = MTMStrategyService.evaluate("RELIANCE", tech, candles)
    assert rec.symbol == "RELIANCE"
    assert rec.signal in ("BUY", "WATCH")
    assert rec.setup_score >= 60.0
    assert rec.stop_loss < rec.entry_low
    assert rec.target_1 > rec.entry_high
    assert rec.risk_reward >= 2.0
    assert len(rec.reasons) > 0

