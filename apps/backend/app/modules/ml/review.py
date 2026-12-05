"""Log today's 10-day forecasts and score them once 10 later sessions exist."""

from datetime import datetime, timezone
from typing import Dict, List, Optional, Sequence, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.brokers.base import CandleData
from app.modules.instruments.models import Instrument
from app.modules.market_data.models import MarketCandle
from app.modules.ml.feature_pipeline import FeaturePipeline
from app.modules.ml.models import MLPrediction
from app.modules.ml.ranker import MLRankerEngine
from app.modules.ml.train_ranker import HORIZON, COST

RoundTrip = COST


def _day(ts: datetime):
    return ts.date() if hasattr(ts, "date") else ts


def realized_return(closes_by_day: Sequence[Tuple], as_of, horizon: int = HORIZON) -> Optional[float]:
    """closes_by_day is sorted (date, close). Return is None until `horizon` later sessions exist."""
    days = [day for day, _ in closes_by_day]
    if as_of not in days:
        return None
    idx = days.index(as_of)
    if idx + horizon >= len(closes_by_day):
        return None
    start = closes_by_day[idx][1]
    end = closes_by_day[idx + horizon][1]
    if not start:
        return None
    return (end / start) - 1.0


async def _daily_panel(session: AsyncSession) -> Dict[str, List[CandleData]]:
    rows = (await session.execute(
        select(Instrument.symbol, MarketCandle)
        .join(MarketCandle, MarketCandle.instrument_id == Instrument.id)
        .where(MarketCandle.timeframe == "1d")
    )).all()
    panel: Dict[str, List[CandleData]] = {}
    for symbol, candle in rows:
        panel.setdefault(symbol, []).append(CandleData(
            timestamp=candle.timestamp,
            open=float(candle.open),
            high=float(candle.high),
            low=float(candle.low),
            close=float(candle.close),
            volume=int(candle.volume or 0),
        ))
    for symbol in panel:
        panel[symbol].sort(key=lambda c: c.timestamp)
    return panel


async def record_predictions(session: AsyncSession) -> int:
    """Store one forecast per symbol for the latest daily bar. Skips a symbol already logged that day."""
    panel = await _daily_panel(session)
    nifty = panel.get("^NSEI") or panel.get("NIFTY") or []
    nifty_ret = 0.0
    if len(nifty) > 20 and nifty[-21].close:
        nifty_ret = (nifty[-1].close - nifty[-21].close) / nifty[-21].close
    written = 0
    for symbol, candles in panel.items():
        if symbol.startswith("^") or len(candles) < 60:
            continue
        features = FeaturePipeline.extract_features(candles)
        if not features:
            continue
        features["nifty_return_20d"] = nifty_ret
        pred = MLRankerEngine.predict_rank(symbol, features)
        as_of = _day(candles[-1].timestamp)
        existing = (await session.execute(
            select(MLPrediction).where(MLPrediction.symbol == symbol, MLPrediction.as_of == as_of)
        )).scalars().first()
        if existing:
            continue
        session.add(MLPrediction(
            symbol=symbol,
            as_of=as_of,
            close=candles[-1].close,
            predicted_return_10d=pred.expected_return_10d / 100.0,
            win_probability=pred.win_probability,
            model_version=pred.model_version,
        ))
        written += 1
    if written:
        await session.commit()
    return written


async def resolve_predictions(session: AsyncSession) -> int:
    panel = await _daily_panel(session)
    pending = (await session.execute(
        select(MLPrediction).where(MLPrediction.resolved_at.is_(None))
    )).scalars().all()
    resolved = 0
    now = datetime.now(timezone.utc)
    for row in pending:
        candles = panel.get(row.symbol) or []
        series = [(_day(c.timestamp), c.close) for c in candles]
        outcome = realized_return(series, row.as_of)
        if outcome is None:
            continue
        predicted_up = float(row.predicted_return_10d) > 0
        actual_up = outcome > RoundTrip
        row.realized_return_10d = round(outcome, 6)
        row.direction_hit = predicted_up == actual_up
        row.resolved_at = now
        resolved += 1
    if resolved:
        await session.commit()
    return resolved


async def review_summary(session: AsyncSession) -> dict:
    rows = (await session.execute(select(MLPrediction).order_by(MLPrediction.as_of.desc()))).scalars().all()
    resolved = [r for r in rows if r.resolved_at is not None]
    hits = [r for r in resolved if r.direction_hit]
    return {
        "logged": len(rows),
        "resolved": len(resolved),
        "pending": len(rows) - len(resolved),
        "direction_hit_rate": round(len(hits) / len(resolved), 4) if resolved else None,
        "recent": [
            {
                "symbol": r.symbol,
                "as_of": r.as_of.isoformat(),
                "predicted_return_10d_pct": float(r.predicted_return_10d) * 100.0,
                "realized_return_10d_pct": None if r.realized_return_10d is None else float(r.realized_return_10d) * 100.0,
                "direction_hit": r.direction_hit,
                "model_version": r.model_version,
            }
            for r in rows[:20]
        ],
    }
