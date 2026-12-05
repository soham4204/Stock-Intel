import numpy as np
from typing import List, Dict, Any, Optional
from app.integrations.brokers.base import CandleData
from app.modules.technical.calculations import (
    calculate_ema,
    calculate_sma,
    calculate_rsi,
    calculate_macd,
    calculate_atr,
    calculate_bollinger_bands,
    calculate_adx
)

class FeaturePipeline:
    """Generates normalized quantitative feature vectors for ML ranking without lookahead bias."""

    @classmethod
    def extract_features(cls, candles: List[CandleData]) -> Optional[Dict[str, float]]:
        if not candles or len(candles) < 50:
            return None

        # Sort chronologically
        candles_sorted = sorted(candles, key=lambda c: c.timestamp)
        closes = np.array([c.close for c in candles_sorted], dtype=np.float64)
        highs = np.array([c.high for c in candles_sorted], dtype=np.float64)
        lows = np.array([c.low for c in candles_sorted], dtype=np.float64)
        volumes = np.array([c.volume for c in candles_sorted], dtype=np.float64)

        n = len(closes)
        idx = n - 1

        # Calculate indicators
        ema_20 = calculate_ema(closes, 20)
        ema_50 = calculate_ema(closes, 50)
        ema_200 = calculate_ema(closes, 200) if n >= 200 else np.full_like(closes, np.nan)
        rsi_14 = calculate_rsi(closes, 14)
        macd_res = calculate_macd(closes, 12, 26, 9)
        atr_14 = calculate_atr(highs, lows, closes, 14)
        adx_14 = calculate_adx(highs, lows, closes, 14)
        bb = calculate_bollinger_bands(closes, 20, 2.0)
        vol_sma_20 = calculate_sma(volumes, 20)

        # Feature normalization
        curr_close = closes[idx]
        f_dist_ema20 = (curr_close - ema_20[idx]) / ema_20[idx] if not np.isnan(ema_20[idx]) and ema_20[idx] > 0 else 0.0
        f_dist_ema50 = (curr_close - ema_50[idx]) / ema_50[idx] if not np.isnan(ema_50[idx]) and ema_50[idx] > 0 else 0.0
        f_dist_ema200 = (curr_close - ema_200[idx]) / ema_200[idx] if not np.isnan(ema_200[idx]) and ema_200[idx] > 0 else 0.0

        f_rsi = rsi_14[idx] if not np.isnan(rsi_14[idx]) else 50.0
        f_rsi_slope_5 = (rsi_14[idx] - rsi_14[idx - 5]) if (idx >= 5 and not np.isnan(rsi_14[idx - 5])) else 0.0

        f_macd_hist = macd_res["histogram"][idx] if not np.isnan(macd_res["histogram"][idx]) else 0.0
        f_adx = adx_14[idx] if not np.isnan(adx_14[idx]) else 20.0

        f_atr_pct = (atr_14[idx] / curr_close) * 100.0 if not np.isnan(atr_14[idx]) and curr_close > 0 else 2.0
        f_bb_width = bb["bandwidth"][idx] if not np.isnan(bb["bandwidth"][idx]) else 0.05

        v_avg = vol_sma_20[idx]
        f_vol_ratio = (volumes[idx] / v_avg) if (v_avg and not np.isnan(v_avg) and v_avg > 0) else 1.0

        # Return-based features
        ret_5 = (closes[idx] - closes[idx - 5]) / closes[idx - 5] if idx >= 5 else 0.0
        ret_20 = (closes[idx] - closes[idx - 20]) / closes[idx - 20] if idx >= 20 else 0.0

        return {
            "dist_ema_20": round(float(f_dist_ema20), 4),
            "dist_ema_50": round(float(f_dist_ema50), 4),
            "dist_ema_200": round(float(f_dist_ema200), 4),
            "rsi_14": round(float(f_rsi), 2),
            "rsi_slope_5": round(float(f_rsi_slope_5), 2),
            "macd_histogram": round(float(f_macd_hist), 4),
            "adx_14": round(float(f_adx), 2),
            "atr_pct": round(float(f_atr_pct), 2),
            "bb_bandwidth": round(float(f_bb_width), 4),
            "volume_ratio": round(float(f_vol_ratio), 2),
            "return_5d": round(float(ret_5), 4),
            "return_20d": round(float(ret_20), 4),
        }

