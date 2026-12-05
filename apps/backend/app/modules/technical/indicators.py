from typing import List, Dict, Any, Optional
from datetime import datetime
import numpy as np
from pydantic import BaseModel
from app.integrations.brokers.base import CandleData
from app.modules.technical.calculations import (
    calculate_ema,
    calculate_sma,
    calculate_rsi,
    calculate_atr,
    calculate_macd,
    calculate_bollinger_bands,
    calculate_adx,
)

class TechnicalIndicatorsSnapshot(BaseModel):
    timestamp: datetime
    close: float
    ema_20: Optional[float] = None
    ema_50: Optional[float] = None
    ema_200: Optional[float] = None
    sma_50: Optional[float] = None
    sma_200: Optional[float] = None
    rsi_14: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_histogram: Optional[float] = None
    atr_14: Optional[float] = None
    adx_14: Optional[float] = None
    bb_upper: Optional[float] = None
    bb_middle: Optional[float] = None
    bb_lower: Optional[float] = None
    bb_bandwidth: Optional[float] = None
    volume_20_avg: Optional[float] = None
    volume_ratio: Optional[float] = None

class TechnicalEngine:
    """Computes technical indicator snapshots from candle arrays."""

    @staticmethod
    def compute(candles: List[CandleData]) -> Optional[TechnicalIndicatorsSnapshot]:
        if not candles or len(candles) < 20:
            return None

        # Sort chronologically
        candles_sorted = sorted(candles, key=lambda c: c.timestamp)
        closes = np.array([c.close for c in candles_sorted], dtype=np.float64)
        highs = np.array([c.high for c in candles_sorted], dtype=np.float64)
        lows = np.array([c.low for c in candles_sorted], dtype=np.float64)
        volumes = np.array([c.volume for c in candles_sorted], dtype=np.float64)

        ema_20 = calculate_ema(closes, 20)
        ema_50 = calculate_ema(closes, 50)
        ema_200 = calculate_ema(closes, 200) if len(closes) >= 200 else np.full_like(closes, np.nan)
        sma_50 = calculate_sma(closes, 50)
        sma_200 = calculate_sma(closes, 200) if len(closes) >= 200 else np.full_like(closes, np.nan)
        rsi_14 = calculate_rsi(closes, 14)
        atr_14 = calculate_atr(highs, lows, closes, 14)
        macd_dict = calculate_macd(closes, 12, 26, 9)
        adx_14 = calculate_adx(highs, lows, closes, 14)
        bb_dict = calculate_bollinger_bands(closes, 20, 2.0)
        vol_sma_20 = calculate_sma(volumes, 20)

        # Get latest index
        i = len(candles_sorted) - 1
        curr_vol = volumes[i]
        v_avg = vol_sma_20[i]
        vol_ratio = (curr_vol / v_avg) if (v_avg and not np.isnan(v_avg) and v_avg > 0) else 1.0

        def _val(arr: np.ndarray) -> Optional[float]:
            v = arr[i]
            return round(float(v), 2) if not np.isnan(v) else None

        return TechnicalIndicatorsSnapshot(
            timestamp=candles_sorted[i].timestamp,
            close=round(float(closes[i]), 2),
            ema_20=_val(ema_20),
            ema_50=_val(ema_50),
            ema_200=_val(ema_200),
            sma_50=_val(sma_50),
            sma_200=_val(sma_200),
            rsi_14=_val(rsi_14),
            macd=_val(macd_dict["macd"]),
            macd_signal=_val(macd_dict["signal"]),
            macd_histogram=_val(macd_dict["histogram"]),
            atr_14=_val(atr_14),
            adx_14=_val(adx_14),
            bb_upper=_val(bb_dict["upper"]),
            bb_middle=_val(bb_dict["middle"]),
            bb_lower=_val(bb_dict["lower"]),
            bb_bandwidth=_val(bb_dict["bandwidth"]),
            volume_20_avg=round(float(v_avg), 0) if not np.isnan(v_avg) else None,
            volume_ratio=round(float(vol_ratio), 2)
        )

