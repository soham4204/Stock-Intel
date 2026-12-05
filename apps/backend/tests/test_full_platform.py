import pytest
from datetime import datetime, timedelta
from app.integrations.brokers.base import CandleData
from app.modules.ml.feature_pipeline import FeaturePipeline
from app.modules.ml.regime_classifier import MarketRegimeEngine
from app.modules.ml.ranker import MLRankerEngine
from app.modules.fundamentals.service import FundamentalEngine

def test_feature_pipeline_and_ml_ranker():
    # Build 60 candles
    candles = []
    base_date = datetime(2026, 1, 1)
    p = 1000.0

    for i in range(60):
        p += 5.0
        candles.append(CandleData(
            timestamp=base_date + timedelta(days=i),
            open=p - 1.0,
            high=p + 3.0,
            low=p - 2.0,
            close=p,
            volume=500000 + (i * 5000)
        ))

    features = FeaturePipeline.extract_features(candles)
    assert features is not None
    assert "dist_ema_50" in features
    assert "rsi_14" in features
    assert "volume_ratio" in features

    pred = MLRankerEngine.predict_rank("RELIANCE", features)
    assert pred.symbol == "RELIANCE"
    assert 0.0 <= pred.ml_score <= 100.0
    assert 0.0 <= pred.win_probability <= 1.0
    assert len(pred.key_drivers) > 0

def test_market_regime_engine():
    candles = []
    base_date = datetime(2026, 1, 1)
    p = 500.0

    for i in range(60):
        p += 4.0 # Uptrend
        candles.append(CandleData(
            timestamp=base_date + timedelta(days=i),
            open=p - 1.0,
            high=p + 3.0,
            low=p - 2.0,
            close=p,
            volume=300000
        ))

    regime = MarketRegimeEngine.evaluate_regime(candles)
    assert regime.regime in ("BULLISH_TREND", "RANGEBOUND", "HIGH_VOLATILITY", "BEARISH_TREND")
    assert regime.confidence > 0.0
    assert regime.volatility_score > 0.0

