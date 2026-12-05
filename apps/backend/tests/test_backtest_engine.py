from datetime import datetime, timedelta
import pytest
from app.integrations.brokers.base import CandleData
from app.modules.backtesting.engine import BacktestEngine

def test_backtest_engine_run():
    # Construct 120 bars of synthetic trend with pullbacks
    candles = []
    base_date = datetime(2025, 1, 1)
    p = 500.0

    for i in range(120):
        # Sine-wave trending upward
        delta = 3.0 if (i % 8 < 5) else -2.0
        p += delta
        candles.append(CandleData(
            timestamp=base_date + timedelta(days=i),
            open=round(p - 1.0, 2),
            high=round(p + 3.0, 2),
            low=round(p - 2.0, 2),
            close=round(p, 2),
            volume=200000 + (i * 2000)
        ))

    engine = BacktestEngine(initial_capital=100000.0)
    res = engine.run("TEST_STOCK", candles)

    assert res.symbol == "TEST_STOCK"
    assert res.initial_capital == 100000.0
    assert res.final_equity > 0
    assert res.max_drawdown_pct >= 0.0
    assert isinstance(res.trades, list)

