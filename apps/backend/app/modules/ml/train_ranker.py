"""Walk-forward LightGBM swing ranker.

Features at date t use only bars through t. The 10-day forward return is the label
and is never an input. Splits are expanding windows with a 10-day purge.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from app.integrations.brokers.base import CandleData
from app.modules.technical.calculations import (
    calculate_adx,
    calculate_atr,
    calculate_bollinger_bands,
    calculate_ema,
    calculate_macd,
    calculate_rsi,
    calculate_sma,
)

FEATURE_COLUMNS = [
    "dist_ema_20",
    "dist_ema_50",
    "dist_ema_200",
    "rsi_14",
    "rsi_slope_5",
    "macd_histogram",
    "adx_14",
    "atr_pct",
    "bb_bandwidth",
    "volume_ratio",
    "return_5d",
    "return_20d",
    "nifty_return_20d",
]

ARTIFACT_DIR = Path(__file__).resolve().parent / "artifacts"
HORIZON = 10
COST = 0.003
PURGE = 10


def _finite(value: float, default: float = 0.0) -> float:
    if value is None or not np.isfinite(value):
        return default
    return float(value)


def build_rows(
    symbol_candles: Dict[str, Sequence[CandleData]],
    nifty_candles: Sequence[CandleData],
) -> List[Dict[str, Any]]:
    """Point-in-time rows. The last HORIZON sessions of each symbol are unlabeled and dropped."""
    nifty_ret = _return_by_date(nifty_candles, 20)
    rows: List[Dict[str, Any]] = []
    for candles in symbol_candles.values():
        ordered = sorted(candles, key=lambda c: c.timestamp)
        if len(ordered) < 60 + HORIZON:
            continue
        frame = _feature_rows(ordered)
        for i, feat in enumerate(frame):
            if i + HORIZON >= len(ordered):
                continue
            if feat is None:
                continue
            future = ordered[i + HORIZON].close / ordered[i].close - 1.0
            day = ordered[i].timestamp.date().isoformat()
            feat = dict(feat)
            feat["nifty_return_20d"] = nifty_ret.get(day, 0.0)
            feat["forward_return_10d"] = float(future)
            feat["win"] = 1 if future > COST else 0
            feat["date"] = day
            rows.append(feat)
    rows.sort(key=lambda r: r["date"])
    return rows


def _return_by_date(candles: Sequence[CandleData], lookback: int) -> Dict[str, float]:
    ordered = sorted(candles, key=lambda c: c.timestamp)
    out: Dict[str, float] = {}
    closes = [c.close for c in ordered]
    for i, candle in enumerate(ordered):
        if i < lookback or closes[i - lookback] <= 0:
            out[candle.timestamp.date().isoformat()] = 0.0
        else:
            out[candle.timestamp.date().isoformat()] = (closes[i] - closes[i - lookback]) / closes[i - lookback]
    return out


def _feature_rows(ordered: Sequence[CandleData]) -> List[Optional[Dict[str, float]]]:
    closes = np.array([c.close for c in ordered], dtype=np.float64)
    highs = np.array([c.high for c in ordered], dtype=np.float64)
    lows = np.array([c.low for c in ordered], dtype=np.float64)
    volumes = np.array([c.volume for c in ordered], dtype=np.float64)
    ema_20 = calculate_ema(closes, 20)
    ema_50 = calculate_ema(closes, 50)
    ema_200 = calculate_ema(closes, 200) if len(closes) >= 200 else np.full_like(closes, np.nan)
    rsi_14 = calculate_rsi(closes, 14)
    macd_res = calculate_macd(closes, 12, 26, 9)
    atr_14 = calculate_atr(highs, lows, closes, 14)
    adx_14 = calculate_adx(highs, lows, closes, 14)
    bb = calculate_bollinger_bands(closes, 20, 2.0)
    vol_sma = calculate_sma(volumes, 20)
    rows: List[Optional[Dict[str, float]]] = []
    for idx in range(len(ordered)):
        if idx < 50:
            rows.append(None)
            continue
        close = closes[idx]
        dist20 = (close - ema_20[idx]) / ema_20[idx] if np.isfinite(ema_20[idx]) and ema_20[idx] > 0 else 0.0
        dist50 = (close - ema_50[idx]) / ema_50[idx] if np.isfinite(ema_50[idx]) and ema_50[idx] > 0 else 0.0
        dist200 = (close - ema_200[idx]) / ema_200[idx] if np.isfinite(ema_200[idx]) and ema_200[idx] > 0 else 0.0
        rsi = _finite(rsi_14[idx], 50.0)
        rsi_prev = rsi_14[idx - 5] if idx >= 5 else np.nan
        vol_avg = vol_sma[idx]
        rows.append({
            "dist_ema_20": dist20,
            "dist_ema_50": dist50,
            "dist_ema_200": dist200,
            "rsi_14": rsi,
            "rsi_slope_5": (rsi - _finite(rsi_prev, rsi)),
            "macd_histogram": _finite(macd_res["histogram"][idx]),
            "adx_14": _finite(adx_14[idx], 20.0),
            "atr_pct": (_finite(atr_14[idx]) / close * 100.0) if close else 0.0,
            "bb_bandwidth": _finite(bb["bandwidth"][idx], 0.05),
            "volume_ratio": (volumes[idx] / vol_avg) if np.isfinite(vol_avg) and vol_avg > 0 else 1.0,
            "return_5d": (close - closes[idx - 5]) / closes[idx - 5] if idx >= 5 and closes[idx - 5] else 0.0,
            "return_20d": (close - closes[idx - 20]) / closes[idx - 20] if idx >= 20 and closes[idx - 20] else 0.0,
        })
    return rows


def _matrix(rows: Sequence[Dict[str, Any]]) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    x = np.array([[float(r[c]) for c in FEATURE_COLUMNS] for r in rows], dtype=np.float64)
    y_ret = np.array([float(r["forward_return_10d"]) for r in rows], dtype=np.float64)
    y_win = np.array([int(r["win"]) for r in rows], dtype=np.int32)
    return x, y_ret, y_win


def _spearman(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 3:
        return 0.0
    ra = a.argsort().argsort().astype(np.float64)
    rb = b.argsort().argsort().astype(np.float64)
    ra -= ra.mean()
    rb -= rb.mean()
    denom = np.sqrt((ra ** 2).sum() * (rb ** 2).sum())
    if denom == 0:
        return 0.0
    return float((ra * rb).sum() / denom)


def _auc(y_true: np.ndarray, scores: np.ndarray) -> float:
    pos = scores[y_true == 1]
    neg = scores[y_true == 0]
    if len(pos) == 0 or len(neg) == 0:
        return 0.5
    # Mann-Whitney
    order = np.argsort(scores)
    ranks = np.empty(len(scores), dtype=np.float64)
    ranks[order] = np.arange(1, len(scores) + 1)
    sum_pos = ranks[y_true == 1].sum()
    return float((sum_pos - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def _top_decile_precision(y_win: np.ndarray, predicted_return: np.ndarray) -> float:
    n = max(1, len(predicted_return) // 10)
    idx = np.argsort(predicted_return)[-n:]
    return float(y_win[idx].mean()) if n else 0.0


def walk_forward(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    import lightgbm as lgb

    if len(rows) < 80:
        raise ValueError(f"Need at least 80 labeled rows to train, got {len(rows)}")
    dates = sorted({r["date"] for r in rows})
    cuts = [int(len(dates) * p) for p in (0.55, 0.7, 0.85)]
    test_returns: List[float] = []
    test_wins: List[int] = []
    test_pred_ret: List[float] = []
    test_pred_win: List[float] = []
    last_reg = None
    last_clf = None
    for cut in cuts:
        if cut <= PURGE or cut >= len(dates) - 5:
            continue
        train_end = dates[max(0, cut - PURGE)]
        test_start = dates[cut]
        test_end = dates[min(len(dates) - 1, cut + max(5, len(dates) // 10))]
        train_rows = [r for r in rows if r["date"] < train_end]
        test_rows = [r for r in rows if test_start <= r["date"] <= test_end]
        if len(train_rows) < 40 or len(test_rows) < 10:
            continue
        if len({r["win"] for r in train_rows}) < 2:
            continue
        x_train, y_ret, y_win = _matrix(train_rows)
        x_test, y_ret_t, y_win_t = _matrix(test_rows)
        reg_params = {
            "objective": "regression",
            "num_leaves": 15,
            "max_depth": 4,
            "min_child_samples": 50,
            "learning_rate": 0.05,
            "verbosity": -1,
        }
        clf_params = {
            "objective": "binary",
            "num_leaves": 15,
            "max_depth": 4,
            "min_child_samples": 50,
            "learning_rate": 0.05,
            "verbosity": -1,
        }
        reg = lgb.train(reg_params, lgb.Dataset(x_train, label=y_ret), num_boost_round=80)
        clf = lgb.train(clf_params, lgb.Dataset(x_train, label=y_win), num_boost_round=80)
        pred_ret = reg.predict(x_test)
        pred_win = clf.predict(x_test)
        test_returns.extend(y_ret_t.tolist())
        test_wins.extend(y_win_t.tolist())
        test_pred_ret.extend(pred_ret.tolist())
        test_pred_win.extend(pred_win.tolist())
        last_reg, last_clf = reg, clf

    if last_reg is None:
        raise ValueError("Walk-forward produced no valid fold")

    # Refit on all but the last purge window so the served model sees the latest labeled data.
    final_cut = dates[max(0, len(dates) - PURGE - 1)]
    final_rows = [r for r in rows if r["date"] <= final_cut]
    x_all, y_ret, y_win = _matrix(final_rows)
    if len(set(y_win.tolist())) < 2:
        y_win = y_win.copy()
        y_win[0] = 1 - int(y_win[0])
    last_reg = lgb.train(
        {"objective": "regression", "num_leaves": 15, "max_depth": 4, "min_child_samples": 50, "learning_rate": 0.05, "verbosity": -1},
        lgb.Dataset(x_all, label=y_ret),
        num_boost_round=80,
    )
    last_clf = lgb.train(
        {"objective": "binary", "num_leaves": 15, "max_depth": 4, "min_child_samples": 50, "learning_rate": 0.05, "verbosity": -1},
        lgb.Dataset(x_all, label=y_win),
        num_boost_round=80,
    )
    realized = np.array(test_returns, dtype=np.float64)
    pred = np.array(test_pred_ret, dtype=np.float64)
    wins = np.array(test_wins, dtype=np.int32)
    win_scores = np.array(test_pred_win, dtype=np.float64)
    ic = _spearman(pred, realized) if len(pred) else 0.0
    return {
        "regressor": last_reg,
        "classifier": last_clf,
        "oos_ic": round(ic, 4),
        "oos_auc": round(_auc(wins, win_scores) if len(wins) else 0.5, 4),
        "oos_top_decile_precision": round(_top_decile_precision(wins, pred) if len(pred) else 0.0, 4),
        "n_rows": len(rows),
        "n_test": int(len(pred)),
    }


def load_meta() -> Dict[str, Any]:
    path = ARTIFACT_DIR / "model_meta.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_artifacts(result: Dict[str, Any], replace_if_better: bool = True) -> bool:
    previous = load_meta()
    old_ic = float(previous.get("oos_ic", -1.0))
    if replace_if_better and previous and result["oos_ic"] < old_ic:
        return False
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    result["regressor"].save_model(str(ARTIFACT_DIR / "lgbm_return.txt"))
    result["classifier"].save_model(str(ARTIFACT_DIR / "lgbm_win.txt"))
    meta = {
        "model_version": f"lgbm-swing-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "features": FEATURE_COLUMNS,
        "oos_ic": result["oos_ic"],
        "oos_auc": result["oos_auc"],
        "oos_top_decile_precision": result["oos_top_decile_precision"],
        "n_rows": result["n_rows"],
        "n_test": result["n_test"],
        "horizon_days": HORIZON,
        "round_trip_cost": COST,
        "better_than_heuristic": result["oos_ic"] > 0.02,
    }
    (ARTIFACT_DIR / "model_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return True


def train_from_candles(
    symbol_candles: Dict[str, Sequence[CandleData]],
    nifty_candles: Sequence[CandleData],
    replace_if_better: bool = True,
) -> Dict[str, Any]:
    rows = build_rows(symbol_candles, nifty_candles)
    result = walk_forward(rows)
    saved = save_artifacts(result, replace_if_better=replace_if_better)
    return {"saved": saved, **{k: v for k, v in result.items() if k not in ("regressor", "classifier")}}


def main() -> None:
    import yfinance as yf

    from app.integrations.brokers.yfinance_provider import YFinanceProvider

    provider = YFinanceProvider()

    def _history(ticker: str, period: str = "2y"):
        df = yf.Ticker(ticker).history(interval="1d", period=period, auto_adjust=False)
        candles = []
        for index, row in df.iterrows():
            try:
                close = float(row["Close"])
                if close <= 0 or np.isnan(close):
                    continue
                candles.append(CandleData(
                    timestamp=index.to_pydatetime(),
                    open=float(row["Open"]),
                    high=float(row["High"]),
                    low=float(row["Low"]),
                    close=close,
                    volume=int(row["Volume"]) if row["Volume"] == row["Volume"] else 0,
                ))
            except (TypeError, ValueError, KeyError):
                continue
        return candles

    import asyncio
    symbols = [m.symbol for m in asyncio.get_event_loop().run_until_complete(provider.get_instruments())]
    panel = {}
    for symbol in symbols:
        print(f"fetch {symbol}")
        panel[symbol] = _history(f"{symbol}.NS")
    nifty = _history("^NSEI")
    summary = train_from_candles(panel, nifty, replace_if_better=True)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
