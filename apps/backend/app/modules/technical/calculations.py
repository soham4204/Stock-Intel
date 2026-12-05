import numpy as np
from typing import Dict, Any, List

def calculate_sma(series: np.ndarray, period: int) -> np.ndarray:
    """Calculates Simple Moving Average."""
    out = np.full_like(series, np.nan, dtype=np.float64)
    if len(series) < period:
        return out
    cumsum = np.cumsum(np.insert(series, 0, 0))
    out[period - 1:] = (cumsum[period:] - cumsum[:-period]) / period
    return out

def calculate_ema(series: np.ndarray, period: int) -> np.ndarray:
    """Calculates Exponential Moving Average with smoothing multiplier 2/(period+1)."""
    out = np.full_like(series, np.nan, dtype=np.float64)
    if len(series) < period:
        return out
    # Initialize with SMA of first 'period' values
    out[period - 1] = np.mean(series[:period])
    alpha = 2.0 / (period + 1.0)
    for i in range(period, len(series)):
        out[i] = (series[i] * alpha) + (out[i - 1] * (1.0 - alpha))
    return out

def calculate_rsi(series: np.ndarray, period: int = 14) -> np.ndarray:
    """Calculates Relative Strength Index (Wilder's RSI)."""
    out = np.full_like(series, np.nan, dtype=np.float64)
    if len(series) <= period:
        return out
    deltas = np.diff(series)
    gains = np.where(deltas > 0, deltas, 0.0)
    losses = np.where(deltas < 0, -deltas, 0.0)

    # Initial average
    avg_gain = np.mean(gains[:period])
    avg_loss = np.mean(losses[:period])

    if avg_loss == 0:
        out[period] = 100.0
    else:
        rs = avg_gain / avg_loss
        out[period] = 100.0 - (100.0 / (1.0 + rs))

    for i in range(period, len(deltas)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        if avg_loss == 0:
            out[i + 1] = 100.0
        else:
            rs = avg_gain / avg_loss
            out[i + 1] = 100.0 - (100.0 / (1.0 + rs))
    return out

def calculate_atr(high: np.ndarray, low: np.ndarray, close: np.ndarray, period: int = 14) -> np.ndarray:
    """Calculates Average True Range (ATR)."""
    out = np.full_like(close, np.nan, dtype=np.float64)
    n = len(close)
    if n < period + 1:
        return out

    tr = np.zeros(n, dtype=np.float64)
    tr[0] = high[0] - low[0]
    for i in range(1, n):
        tr1 = high[i] - low[i]
        tr2 = abs(high[i] - close[i - 1])
        tr3 = abs(low[i] - close[i - 1])
        tr[i] = max(tr1, tr2, tr3)

    out[period] = np.mean(tr[1:period + 1])
    for i in range(period + 1, n):
        out[i] = (out[i - 1] * (period - 1) + tr[i]) / period
    return out

def calculate_macd(
    series: np.ndarray,
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9
) -> Dict[str, np.ndarray]:
    """Calculates Moving Average Convergence Divergence (MACD)."""
    fast_ema = calculate_ema(series, fast_period)
    slow_ema = calculate_ema(series, slow_period)
    macd_line = fast_ema - slow_ema

    # Signal line is EMA of macd_line (skipping leading NaNs)
    valid_idx = np.where(~np.isnan(macd_line))[0]
    signal_line = np.full_like(macd_line, np.nan)
    if len(valid_idx) >= signal_period:
        first_valid = valid_idx[0]
        macd_valid = macd_line[first_valid:]
        sig_valid = calculate_ema(macd_valid, signal_period)
        signal_line[first_valid:] = sig_valid

    hist = macd_line - signal_line
    return {
        "macd": macd_line,
        "signal": signal_line,
        "histogram": hist
    }

def calculate_bollinger_bands(series: np.ndarray, period: int = 20, num_std: float = 2.0) -> Dict[str, np.ndarray]:
    """Calculates Bollinger Bands (Middle, Upper, Lower, Bandwidth)."""
    middle = calculate_sma(series, period)
    upper = np.full_like(series, np.nan, dtype=np.float64)
    lower = np.full_like(series, np.nan, dtype=np.float64)
    bandwidth = np.full_like(series, np.nan, dtype=np.float64)

    for i in range(period - 1, len(series)):
        window = series[i - period + 1 : i + 1]
        std = np.std(window)
        upper[i] = middle[i] + (num_std * std)
        lower[i] = middle[i] - (num_std * std)
        if middle[i] > 0:
            bandwidth[i] = (upper[i] - lower[i]) / middle[i]

    return {
        "upper": upper,
        "middle": middle,
        "lower": lower,
        "bandwidth": bandwidth
    }

def calculate_adx(high: np.ndarray, low: np.ndarray, close: np.ndarray, period: int = 14) -> np.ndarray:
    """Calculates Average Directional Index (ADX)."""
    n = len(close)
    adx = np.full(n, np.nan, dtype=np.float64)
    if n < (period * 2):
        return adx

    plus_dm = np.zeros(n)
    minus_dm = np.zeros(n)
    tr = np.zeros(n)

    tr[0] = high[0] - low[0]
    for i in range(1, n):
        h_diff = high[i] - high[i - 1]
        l_diff = low[i - 1] - low[i]
        plus_dm[i] = h_diff if (h_diff > l_diff and h_diff > 0) else 0.0
        minus_dm[i] = l_diff if (l_diff > h_diff and l_diff > 0) else 0.0

        tr1 = high[i] - low[i]
        tr2 = abs(high[i] - close[i - 1])
        tr3 = abs(low[i] - close[i - 1])
        tr[i] = max(tr1, tr2, tr3)

    # Wilder smoothing
    smooth_tr = np.zeros(n)
    smooth_pdm = np.zeros(n)
    smooth_mdm = np.zeros(n)

    smooth_tr[period] = np.sum(tr[1:period + 1])
    smooth_pdm[period] = np.sum(plus_dm[1:period + 1])
    smooth_mdm[period] = np.sum(minus_dm[1:period + 1])

    dx = np.zeros(n)
    for i in range(period + 1, n):
        smooth_tr[i] = smooth_tr[i - 1] - (smooth_tr[i - 1] / period) + tr[i]
        smooth_pdm[i] = smooth_pdm[i - 1] - (smooth_pdm[i - 1] / period) + plus_dm[i]
        smooth_mdm[i] = smooth_mdm[i - 1] - (smooth_mdm[i - 1] / period) + minus_dm[i]

        pdi = (100.0 * smooth_pdm[i] / smooth_tr[i]) if smooth_tr[i] != 0 else 0
        mdi = (100.0 * smooth_mdm[i] / smooth_tr[i]) if smooth_tr[i] != 0 else 0
        denom = pdi + mdi
        dx[i] = (100.0 * abs(pdi - mdi) / denom) if denom != 0 else 0

    first_adx_idx = period * 2 - 1
    if first_adx_idx < n:
        adx[first_adx_idx] = np.mean(dx[period : first_adx_idx + 1])
        for i in range(first_adx_idx + 1, n):
            adx[i] = (adx[i - 1] * (period - 1) + dx[i]) / period

    return adx

