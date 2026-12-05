import asyncio
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from sqlalchemy.exc import IntegrityError
from app.modules.instruments.models import Instrument
from app.modules.market_data.models import MarketCandle
from app.integrations.brokers.base import MarketDataProvider, CandleData, QuoteData
from app.integrations.brokers.yfinance_provider import YFinanceProvider
from app.core.logging import logger
from app.core.exceptions import InstrumentNotFoundError, DataValidationError

def _candle_key(ts: datetime) -> datetime:
    if ts.tzinfo is not None:
        ts = ts.astimezone(timezone.utc).replace(tzinfo=None)
    return ts.replace(microsecond=0)


class MarketDataService:
    _quote_cache: Dict[str, Tuple[float, QuoteData]] = {}
    _candle_cache: Dict[Tuple[str, str, str], Tuple[float, List[CandleData]]] = {}
    _yf_semaphore = asyncio.Semaphore(5)

    def __init__(self, session: AsyncSession, provider: Optional[MarketDataProvider] = None):
        self.session = session
        self.provider = provider or YFinanceProvider()

    @staticmethod
    def _candle_ttl(timeframe: str) -> int:
        return 60 if timeframe in ("1m", "5m", "15m", "30m", "1h") else 900

    async def get_or_create_instrument(self, symbol: str, exchange: str = "NSE", sector: Optional[str] = None) -> Instrument:
        clean_symbol = symbol.replace(".NS", "").replace(".BO", "").strip().upper()
        stmt = select(Instrument).where(Instrument.symbol == clean_symbol, Instrument.exchange == exchange)
        res = await self.session.execute(stmt)
        inst = res.scalars().first()
        if not inst:
            inst = Instrument(
                symbol=clean_symbol,
                exchange=exchange,
                company_name=f"{clean_symbol} Ltd",
                sector=sector,
                active=True
            )
            self.session.add(inst)
            try:
                await self.session.commit()
            except IntegrityError:
                await self.session.rollback()
                res = await self.session.execute(stmt)
                inst = res.scalars().first()
            else:
                await self.session.refresh(inst)
        return inst

    @classmethod
    async def fetch_candles_cached(
        cls,
        provider: MarketDataProvider,
        symbol: str,
        timeframe: str = "1d",
        period: str = "2y",
    ) -> List[CandleData]:
        """Fetch candles using TTL cache and bounded concurrency without holding a DB session."""
        clean_sym = symbol.replace(".NS", "").replace(".BO", "").strip().upper()
        cache_key = (clean_sym, timeframe, period)
        now = time.monotonic()
        cached = cls._candle_cache.get(cache_key)
        if cached and (now - cached[0]) < cls._candle_ttl(timeframe):
            return cached[1]

        async with cls._yf_semaphore:
            raw_candles = await provider.get_historical_candles(symbol=clean_sym, interval=timeframe, period=period)

        if not raw_candles:
            raise DataValidationError(f"No market data candles returned for {symbol}")

        cls._candle_cache[cache_key] = (time.monotonic(), raw_candles)
        return raw_candles

    async def sync_candles(
        self,
        symbol: str,
        timeframe: str = "1d",
        period: str = "2y"
    ) -> List[CandleData]:
        clean_sym = symbol.replace(".NS", "").replace(".BO", "").strip().upper()
        cache_key = (clean_sym, timeframe, period)
        now = time.monotonic()
        cached = self._candle_cache.get(cache_key)
        if cached and (now - cached[0]) < self._candle_ttl(timeframe):
            return cached[1]

        inst = await self.get_or_create_instrument(symbol)
        async with self._yf_semaphore:
            raw_candles = await self.provider.get_historical_candles(symbol=inst.symbol, interval=timeframe, period=period)

        if not raw_candles:
            raise DataValidationError(f"No market data candles returned for {symbol}")

        self._candle_cache[cache_key] = (time.monotonic(), raw_candles)

        # Fetch existing timestamps for this instrument and timeframe to avoid duplicates
        stmt = select(MarketCandle.timestamp).where(
            MarketCandle.instrument_id == inst.id,
            MarketCandle.timeframe == timeframe
        )
        res = await self.session.execute(stmt)
        existing_ts = {_candle_key(ts) for ts in res.scalars().all()}

        new_candles = []
        for c in raw_candles:
            ts_normalized = _candle_key(c.timestamp)
            if ts_normalized in existing_ts:
                continue
            existing_ts.add(ts_normalized)
            mc = MarketCandle(
                instrument_id=inst.id,
                timeframe=timeframe,
                timestamp=c.timestamp,
                open=c.open,
                high=c.high,
                low=c.low,
                close=c.close,
                volume=c.volume,
                source="yfinance",
                adjusted=False
            )
            self.session.add(mc)
            new_candles.append(mc)

        if new_candles:
            try:
                await self.session.commit()
                logger.info(f"Ingested {len(new_candles)} new {timeframe} candles for {inst.symbol}")
            except IntegrityError:
                await self.session.rollback()
                logger.warning(f"Skipped duplicate {timeframe} candles for {inst.symbol}")

        return raw_candles

    async def purge_intraday(self, timeframe: str = "5m", keep_days: int = 10) -> int:
        cutoff = datetime.utcnow() - timedelta(days=keep_days)
        result = await self.session.execute(
            delete(MarketCandle).where(
                MarketCandle.timeframe == timeframe,
                MarketCandle.timestamp < cutoff,
            )
        )
        await self.session.commit()
        return result.rowcount or 0

    async def get_latest_quote(self, symbol: str) -> QuoteData:
        clean_sym = symbol.replace(".NS", "").replace(".BO", "").strip().upper()
        now = time.monotonic()
        cached = self._quote_cache.get(clean_sym)
        if cached and (now - cached[0]) < 60:
            return cached[1]
        async with self._yf_semaphore:
            quote = await self.provider.get_quote(symbol)
        self._quote_cache[clean_sym] = (time.monotonic(), quote)
        return quote

