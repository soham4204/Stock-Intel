from __future__ import annotations

import asyncio
import logging
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Deque, Dict, List, Optional

from app.integrations.brokers.angel_provider import AngelOneProvider
from app.integrations.brokers.base import (
    BaseBrokerProvider,
    OHLCVBar,
    QuoteTick,
    TickCallback,
)

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))

INTRADAY_INTERVALS = {"1m", "3m", "5m", "10m", "15m", "30m", "1h"}


@dataclass
class LiveSymbolState:
    """In-memory hot state updated on every WebSocket tick."""
    latest_tick: QuoteTick
    forming_1m: Optional[OHLCVBar] = None
    recent_1m_bars: Deque[OHLCVBar] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.recent_1m_bars is None:
            self.recent_1m_bars = deque(maxlen=390)  # Full 6.5h NSE trading session


class CompositeMarketDataRouter(BaseBrokerProvider):
    """
    Single entry-point market data provider implementing BaseBrokerProvider.
    Routes requests across RAM tick state, Angel One SmartAPI, DB EOD cache,
    and YFinance fallback with zero changes required in quant/screener engines.
    """

    def __init__(
        self,
        primary: AngelOneProvider,
        fallback: BaseBrokerProvider,
        db_daily_loader: Optional[Callable[[str, datetime, datetime], Any]] = None,
        db_daily_saver: Optional[Callable[[str, List[OHLCVBar]], Any]] = None,
    ) -> None:
        self.primary = primary
        self.fallback = fallback
        self._db_daily_loader = db_daily_loader
        self._db_daily_saver = db_daily_saver

        self._live_state: Dict[str, LiveSymbolState] = {}
        self._fundamentals_cache: Dict[str, tuple[float, Dict[str, Any]]] = {}
        self._external_tick_listeners: List[TickCallback] = []
        self._primary_healthy = False

    # ------------------------------------------------------------------
    # Lifecycle & Streaming
    # ------------------------------------------------------------------

    async def initialize(self) -> None:
        await self.fallback.initialize()
        if self.primary.is_configured:
            try:
                await self.primary.initialize()
                self._primary_healthy = True
                logger.info("CompositeMarketDataRouter: AngelOneProvider active as primary.")
            except Exception as exc:
                self._primary_healthy = False
                logger.error(
                    "AngelOneProvider init failed (%s); falling back to YFinanceProvider.",
                    exc,
                )
        else:
            self._primary_healthy = False
            logger.info("CompositeMarketDataRouter: Running in YFinance-only mode.")

    async def start_live_stream(
        self,
        symbols: List[str],
        on_tick: Optional[TickCallback] = None,
    ) -> None:
        if on_tick:
            self._external_tick_listeners.append(on_tick)

        if not self._primary_healthy:
            logger.warning("Skipping live WebSocket stream: primary broker unavailable.")
            return

        await self.primary.start_live_stream(symbols, self._handle_incoming_tick)

    def register_tick_listener(self, callback: TickCallback) -> None:
        """Allow SSE endpoints or paper-trading stop monitors to subscribe to live ticks."""
        self._external_tick_listeners.append(callback)

    def unregister_tick_listener(self, callback: TickCallback) -> None:
        if callback in self._external_tick_listeners:
            self._external_tick_listeners.remove(callback)

    async def _handle_incoming_tick(self, tick: QuoteTick) -> None:
        """Update in-memory LTP, aggregate 1m bars, and fan out to SSE listeners."""
        state = self._live_state.get(tick.symbol)
        minute_bucket = tick.timestamp.replace(second=0, microsecond=0)

        if state is None:
            forming = OHLCVBar(
                symbol=tick.symbol,
                timestamp=minute_bucket,
                open=tick.ltp,
                high=tick.ltp,
                low=tick.ltp,
                close=tick.ltp,
                volume=tick.last_traded_qty,
                vwap=tick.avg_traded_price,
            )
            state = LiveSymbolState(latest_tick=tick, forming_1m=forming)
            self._live_state[tick.symbol] = state
        else:
            state.latest_tick = tick
            bar = state.forming_1m
            if bar is None or bar.timestamp != minute_bucket:
                if bar is not None:
                    state.recent_1m_bars.append(bar)
                state.forming_1m = OHLCVBar(
                    symbol=tick.symbol,
                    timestamp=minute_bucket,
                    open=tick.ltp,
                    high=tick.ltp,
                    low=tick.ltp,
                    close=tick.ltp,
                    volume=tick.last_traded_qty,
                    vwap=tick.avg_traded_price,
                )
            else:
                bar.high = max(bar.high, tick.ltp)
                bar.low = min(bar.low, tick.ltp)
                bar.close = tick.ltp
                bar.volume += tick.last_traded_qty
                if tick.avg_traded_price:
                    bar.vwap = tick.avg_traded_price

        # Fan out concurrently to SSE streams / live order monitors
        if self._external_tick_listeners:
            await asyncio.gather(
                *(cb(tick) for cb in self._external_tick_listeners),
                return_exceptions=True,
            )

    # ------------------------------------------------------------------
    # Quotes Routing (Hot RAM -> Primary REST -> Fallback)
    # ------------------------------------------------------------------

    async def get_quote(self, symbol: str) -> Optional[QuoteTick]:
        clean = symbol.upper().replace(".NS", "").strip()

        # 1. Sub-millisecond RAM hit if WebSocket tick arrived within last 15 seconds
        state = self._live_state.get(clean)
        if state:
            age = (datetime.now(IST) - state.latest_tick.timestamp).total_seconds()
            if age <= 15.0:
                return state.latest_tick

        # 2. Primary broker REST snapshot
        if self._primary_healthy:
            quote = await self.primary.get_quote(clean)
            if quote and quote.ltp > 0:
                return quote

        # 3. Fallback provider (YFinance)
        return await self.fallback.get_quote(symbol)

    # ------------------------------------------------------------------
    # Historical Candles Routing (Intraday vs. DB-Cached Daily Delta)
    # ------------------------------------------------------------------

    async def get_historical_candles(
        self,
        symbol: str,
        interval: str,
        start: datetime,
        end: datetime,
    ) -> List[OHLCVBar]:
        clean = symbol.upper().replace(".NS", "").strip()

        if interval in INTRADAY_INTERVALS:
            return await self._get_intraday_candles(clean, symbol, interval, start, end)

        return await self._get_daily_candles_with_delta(clean, symbol, interval, start, end)

    async def _get_intraday_candles(
        self,
        clean_symbol: str,
        raw_symbol: str,
        interval: str,
        start: datetime,
        end: datetime,
    ) -> List[OHLCVBar]:
        bars: List[OHLCVBar] = []

        if self._primary_healthy:
            bars = await self.primary.get_historical_candles(clean_symbol, interval, start, end)

        if not bars:
            bars = await self.fallback.get_historical_candles(raw_symbol, interval, start, end)

        # Merge live forming candle if querying up to the present moment
        state = self._live_state.get(clean_symbol)
        if state and state.forming_1m and interval == "1m":
            if not bars or bars[-1].timestamp < state.forming_1m.timestamp:
                bars.append(state.forming_1m)
            elif bars[-1].timestamp == state.forming_1m.timestamp:
                bars[-1] = state.forming_1m

        return bars

    async def _get_daily_candles_with_delta(
        self,
        clean_symbol: str,
        raw_symbol: str,
        interval: str,
        start: datetime,
        end: datetime,
    ) -> List[OHLCVBar]:
        cached_bars: List[OHLCVBar] = []
        fetch_start = start

        # 1. Hydrate from SQLite / Neon Postgres if loader is wired
        if self._db_daily_loader and interval == "1d":
            cached_bars = await self._db_daily_loader(clean_symbol, start, end)
            if cached_bars:
                last_cached_ts = cached_bars[-1].timestamp
                # If cached through yesterday's close (or today), fetch only delta
                if last_cached_ts.date() >= (end.date() - timedelta(days=1)):
                    return cached_bars
                fetch_start = last_cached_ts + timedelta(days=1)

        # 2. Fetch missing delta bars from Primary (Angel One) or Fallback (YFinance)
        new_bars: List[OHLCVBar] = []
        if self._primary_healthy and interval == "1d":
            new_bars = await self.primary.get_historical_candles(
                clean_symbol, interval, fetch_start, end
            )

        if not new_bars:
            new_bars = await self.fallback.get_historical_candles(
                raw_symbol, interval, fetch_start, end
            )

        if new_bars and self._db_daily_saver and interval == "1d":
            await self._db_daily_saver(clean_symbol, new_bars)

        merged = {b.timestamp.date(): b for b in cached_bars}
        for b in new_bars:
            merged[b.timestamp.date()] = b

        return [merged[d] for d in sorted(merged.keys())]

    # ------------------------------------------------------------------
    # Fundamentals (Cached YFinance Delegation)
    # ------------------------------------------------------------------

    async def get_fundamentals(self, symbol: str) -> Dict[str, Any]:
        clean = symbol.upper().replace(".NS", "").strip()
        cached = self._fundamentals_cache.get(clean)
        now = datetime.now(IST).timestamp()

        if cached and (now - cached[0]) < 86400:  # 24h TTL
            return cached[1]

        data = await self.fallback.get_fundamentals(symbol)
        if data:
            self._fundamentals_cache[clean] = (now, data)
        return data

    async def stop_live_stream(self) -> None:
        await self.primary.stop_live_stream()

    async def shutdown(self) -> None:
        await self.primary.shutdown()
        await self.fallback.shutdown()