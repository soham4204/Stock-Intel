from typing import Dict, List, Optional

import numpy as np
from pydantic import BaseModel

from app.modules.ml.train_ranker import ARTIFACT_DIR, FEATURE_COLUMNS, load_meta

class MLRankingPrediction(BaseModel):
    symbol: str
    ml_score: float
    win_probability: float
    expected_return_10d: float
    key_drivers: List[str]
    model_version: str = "heuristic-v1"
    oos_ic: Optional[float] = None
    oos_auc: Optional[float] = None
    oos_top_decile_precision: Optional[float] = None
    note: Optional[str] = None


class MLRankerEngine:
    """Serves the trained swing ranker, or the hand-weight heuristic when no artifact exists."""

    WEIGHTS = {
        "dist_ema_50": 18.0,
        "rsi_14": 15.0,
        "macd_histogram": 14.0,
        "adx_14": 12.0,
        "volume_ratio": 16.0,
        "return_5d": 10.0,
        "bb_bandwidth": 8.0,
        "return_20d": 7.0,
    }
    _return_booster = None
    _win_booster = None
    _loaded = False

    @classmethod
    def _ensure_loaded(cls) -> bool:
        if cls._loaded:
            return cls._return_booster is not None
        cls._loaded = True
        return_path = ARTIFACT_DIR / "lgbm_return.txt"
        win_path = ARTIFACT_DIR / "lgbm_win.txt"
        if not return_path.exists() or not win_path.exists():
            return False
        import lightgbm as lgb
        cls._return_booster = lgb.Booster(model_file=str(return_path))
        cls._win_booster = lgb.Booster(model_file=str(win_path))
        return True

    @classmethod
    def reload(cls) -> None:
        cls._loaded = False
        cls._return_booster = None
        cls._win_booster = None
        cls._ensure_loaded()

    @classmethod
    def _heuristic(cls, symbol: str, features: Dict[str, float]) -> MLRankingPrediction:
        score = 50.0
        drivers: List[str] = []
        d_ema50 = features.get("dist_ema_50", 0.0)
        if 0.01 <= d_ema50 <= 0.06:
            score += 15.0
            drivers.append("Optimal EMA 50 pull-back distance (+1% to +6%)")
        elif d_ema50 > 0.10:
            score -= 5.0
            drivers.append("Extended beyond EMA 50 (>10%), risk of mean-reversion")
        elif d_ema50 < 0:
            score -= 10.0

        rsi = features.get("rsi_14", 50.0)
        if 52.0 <= rsi <= 68.0:
            score += 14.0
            drivers.append("RSI 14 in prime acceleration band (52-68)")
        elif rsi > 72.0:
            score -= 4.0
            drivers.append("RSI overbought (>72)")

        if features.get("macd_histogram", 0.0) > 0:
            score += 10.0
            drivers.append("Positive MACD momentum expansion")

        vol_r = features.get("volume_ratio", 1.0)
        if vol_r >= 1.2:
            score += 12.0
            drivers.append(f"Institutional volume surge ({vol_r}x 20-day average)")
        elif vol_r < 0.8:
            score -= 5.0

        adx = features.get("adx_14", 20.0)
        if adx >= 22.0:
            score += 8.0
            drivers.append(f"Strong directional momentum confirmed (ADX {adx})")

        final_score = round(max(5.0, min(95.0, score)), 1)
        if not drivers:
            drivers.append("Heuristic score. No trained LightGBM artifact is loaded.")
        return MLRankingPrediction(
            symbol=symbol,
            ml_score=final_score,
            win_probability=round(0.40 + (final_score / 100.0) * 0.35, 2),
            expected_return_10d=round((final_score - 50.0) * 0.12, 2),
            key_drivers=drivers,
            model_version="heuristic-v1",
            note="Hand-weighted score. This is not a trained model.",
        )

    @classmethod
    def predict_rank(cls, symbol: str, features: Dict[str, float]) -> MLRankingPrediction:
        required = [c for c in FEATURE_COLUMNS if c != "nifty_return_20d"]
        if not features or any(c not in features for c in required) or not cls._ensure_loaded():
            return cls._heuristic(symbol, features or {})

        vector = np.array([[float(features.get(c, 0.0)) for c in FEATURE_COLUMNS]], dtype=np.float64)
        expected = float(cls._return_booster.predict(vector)[0])
        win_prob = float(cls._win_booster.predict(vector)[0])
        win_prob = max(0.01, min(0.99, win_prob))
        score = max(5.0, min(95.0, 50.0 + expected * 400.0))
        meta = load_meta()
        gains = cls._return_booster.feature_importance(importance_type="gain")
        order = np.argsort(gains)[::-1][:3]
        drivers = [f"{FEATURE_COLUMNS[i]} gain {gains[i]:.1f}" for i in order if gains[i] > 0]
        ic = meta.get("oos_ic")
        note = None
        if ic is not None and float(ic) <= 0.02:
            note = "Out-of-sample rank correlation is about zero. This model is not better than the heuristic."
        return MLRankingPrediction(
            symbol=symbol,
            ml_score=round(score, 1),
            win_probability=round(win_prob, 2),
            expected_return_10d=round(expected * 100.0, 2),
            key_drivers=drivers or ["Trained LightGBM swing ranker"],
            model_version=meta.get("model_version", "lgbm-swing"),
            oos_ic=ic,
            oos_auc=meta.get("oos_auc"),
            oos_top_decile_precision=meta.get("oos_top_decile_precision"),
            note=note,
        )
