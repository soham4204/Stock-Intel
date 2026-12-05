import pytest
import numpy as np
from app.modules.technical.calculations import (
    calculate_sma,
    calculate_ema,
    calculate_rsi,
    calculate_atr,
    calculate_macd,
    calculate_adx
)

def test_calculate_sma():
    data = np.array([10.0, 20.0, 30.0, 40.0, 50.0])
    sma = calculate_sma(data, period=3)
    assert np.isnan(sma[0])
    assert np.isnan(sma[1])
    assert pytest.approx(sma[2], 0.01) == 20.0  # (10+20+30)/3
    assert pytest.approx(sma[3], 0.01) == 30.0  # (20+30+40)/3
    assert pytest.approx(sma[4], 0.01) == 40.0  # (30+40+50)/3

def test_calculate_ema():
    data = np.array([10.0, 11.0, 12.0, 13.0, 14.0, 15.0])
    ema = calculate_ema(data, period=3)
    assert np.isnan(ema[0])
    assert np.isnan(ema[1])
    assert pytest.approx(ema[2], 0.01) == 11.0 # Initial SMA
    assert ema[3] > 11.0 # Trend upward
    assert ema[5] > ema[4]

def test_calculate_rsi_boundary():
    # Continual rise should produce RSI near 100
    steady_up = np.linspace(100, 200, 30)
    rsi_up = calculate_rsi(steady_up, period=14)
    assert pytest.approx(rsi_up[-1], 0.1) == 100.0

    # Continual decline should produce RSI near 0
    steady_down = np.linspace(200, 100, 30)
    rsi_down = calculate_rsi(steady_down, period=14)
    assert pytest.approx(rsi_down[-1], 0.1) == 0.0

def test_calculate_atr():
    highs = np.array([105.0, 106.0, 107.0, 108.0] * 5)
    lows = np.array([95.0, 96.0, 97.0, 98.0] * 5)
    closes = np.array([100.0, 101.0, 102.0, 103.0] * 5)
    atr = calculate_atr(highs, lows, closes, period=14)
    assert not np.isnan(atr[-1])
    assert atr[-1] > 0.0

def test_calculate_macd():
    data = np.linspace(100, 200, 50)
    res = calculate_macd(data)
    assert "macd" in res
    assert "signal" in res
    assert "histogram" in res
    assert not np.isnan(res["macd"][-1])

