import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.database import AsyncSessionLocal
from app.core.logging import logger
from app.modules.market_data.service import MarketDataService
from app.modules.paper_trading.service import PaperBrokerService
from app.modules.screener.service import ScreenerService

IST = ZoneInfo("Asia/Kolkata")
scheduler = AsyncIOScheduler(timezone=IST)


async def _paced(symbols, timeframe: str, period: str) -> None:
    async with AsyncSessionLocal() as session:
        market_svc = MarketDataService(session)
        for symbol in symbols:
            try:
                await market_svc.sync_candles(symbol, timeframe=timeframe, period=period)
            except Exception as exc:
                logger.warning(f"[Scheduler] Failed to sync {symbol} {timeframe}: {exc}")
            await asyncio.sleep(0.4)


async def scheduled_candle_sync():
    logger.info("[Scheduler] Starting end-of-session daily candle sync...")
    try:
        async with AsyncSessionLocal() as session:
            market_svc = MarketDataService(session)
            instruments = await market_svc.provider.get_instruments()
            symbols = [inst.symbol for inst in instruments]
        await _paced(symbols, "1d", "2y")
        logger.info("[Scheduler] Daily candle sync completed.")
    except Exception as exc:
        logger.error(f"[Scheduler] Sync error: {exc}")


async def scheduled_screener_run():
    logger.info("[Scheduler] Executing scheduled MTM-01 screener scan...")
    try:
        async with AsyncSessionLocal() as session:
            screener = ScreenerService(session)
            res = await screener.screen_universe(strategy="swing_momentum")
            logger.info(f"[Scheduler] Screener scan complete: found {res.get('candidates_count', 0)} candidates.")
    except Exception as exc:
        logger.error(f"[Scheduler] Screener run error: {exc}")


async def scheduled_intraday_refresh():
    now = datetime.now(IST)
    if now.hour > 15 or (now.hour == 15 and now.minute > 30) or now.hour < 9 or (now.hour == 9 and now.minute < 15):
        return
    logger.info("[Scheduler] Refreshing delayed 5-minute watchlist...")
    try:
        async with AsyncSessionLocal() as session:
            market_svc = MarketDataService(session)
            broker = PaperBrokerService(session)
            portfolio = await broker.get_or_create_default_portfolio()
            positions = await broker.get_positions(portfolio.id)
            instruments = await market_svc.provider.get_instruments()
            symbols = []
            for pos in positions:
                if pos["symbol"] not in symbols:
                    symbols.append(pos["symbol"])
            for inst in instruments:
                if len(symbols) >= 15:
                    break
                if inst.symbol not in symbols:
                    symbols.append(inst.symbol)
        await _paced(symbols, "5m", "5d")
        async with AsyncSessionLocal() as session:
            removed = await MarketDataService(session).purge_intraday("5m", 10)
            if now.hour == 15 and now.minute >= 15:
                prices = {}
                market_svc = MarketDataService(session)
                for symbol in symbols:
                    try:
                        candles = await market_svc.sync_candles(symbol, timeframe="5m", period="5d")
                        if candles:
                            prices[symbol] = candles[-1].close
                    except Exception:
                        continue
                closed = await PaperBrokerService(session).square_off_intraday(prices)
                logger.info(f"[Scheduler] Intraday flat: closed {closed}, purged {removed} old 5m rows.")
    except Exception as exc:
        logger.error(f"[Scheduler] Intraday refresh error: {exc}")


async def scheduled_prediction_review():
    """After the close: log today's forecasts, score any that are 10 sessions old, then retrain."""
    logger.info("[Scheduler] Scoring stored forecasts and refreshing the swing model...")
    try:
        async with AsyncSessionLocal() as session:
            from app.modules.ml.review import record_predictions, resolve_predictions
            logged = await record_predictions(session)
            resolved = await resolve_predictions(session)
            logger.info(f"[Scheduler] Predictions logged={logged} resolved={resolved}.")
        await scheduled_retrain()
    except Exception as exc:
        logger.error(f"[Scheduler] Prediction review error: {exc}")


async def scheduled_retrain():
    logger.info("[Scheduler] LightGBM retrain check...")
    try:
        from sqlalchemy import select

        from app.integrations.brokers.base import CandleData
        from app.modules.instruments.models import Instrument
        from app.modules.market_data.models import MarketCandle
        from app.modules.ml.ranker import MLRankerEngine
        from app.modules.ml.train_ranker import train_from_candles

        async with AsyncSessionLocal() as session:
            rows = (await session.execute(
                select(Instrument.symbol, MarketCandle)
                .join(MarketCandle, MarketCandle.instrument_id == Instrument.id)
                .where(MarketCandle.timeframe == "1d")
            )).all()
        panel: dict = {}
        for symbol, candle in rows:
            panel.setdefault(symbol, []).append(CandleData(
                timestamp=candle.timestamp,
                open=float(candle.open),
                high=float(candle.high),
                low=float(candle.low),
                close=float(candle.close),
                volume=int(candle.volume),
            ))
        nifty = panel.get("^NSEI") or panel.get("NIFTY") or []
        if len(panel) < 5 or len(nifty) < 80:
            logger.info("[Scheduler] Not enough stored daily bars to retrain.")
            return
        summary = train_from_candles(panel, nifty, replace_if_better=True)
        MLRankerEngine.reload()
        logger.info(f"[Scheduler] Retrain result: {summary}")
    except Exception as exc:
        logger.error(f"[Scheduler] Retrain error: {exc}")


def init_scheduler():
    scheduler.add_job(
        scheduled_candle_sync,
        trigger=CronTrigger(day_of_week="mon-fri", hour=15, minute=45, timezone=IST),
        id="job_candle_sync",
        replace_existing=True,
    )
    scheduler.add_job(
        scheduled_screener_run,
        trigger=CronTrigger(day_of_week="mon-fri", hour=16, minute=0, timezone=IST),
        id="job_screener_scan",
        replace_existing=True,
    )
    scheduler.add_job(
        scheduled_intraday_refresh,
        trigger=CronTrigger(day_of_week="mon-fri", hour="9-15", minute="*/5", timezone=IST),
        id="job_intraday",
        replace_existing=True,
    )
    scheduler.add_job(
        scheduled_prediction_review,
        trigger=CronTrigger(day_of_week="mon-fri", hour=16, minute=20, timezone=IST),
        id="job_prediction_review",
        replace_existing=True,
    )
    scheduler.add_job(
        scheduled_retrain,
        trigger=CronTrigger(day_of_week="sun", hour=18, minute=0, timezone=IST),
        id="job_retrain",
        replace_existing=True,
    )
    try:
        scheduler.start()
        logger.info("[Scheduler] APScheduler started on Asia/Kolkata.")
    except Exception as exc:
        logger.warning(f"[Scheduler] Could not start scheduler: {exc}")
