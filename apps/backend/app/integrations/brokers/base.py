from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Awaitable, Callable, Dict, List, Optional


@dataclass(slots=True)
class OHLCVBar:
    symbol: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int
    vwap: Optional[float] = None
    delivery_qty: Optional[int] = None
    delivery_pct: Optional[float] = None


@dataclass(slots=True)
class QuoteTick:
    symbol: str
    ltp: float
    open: float
    high: float
    low: float
    prev_close: float
    volume: int
    last_traded_qty: int = 0
    avg_traded_price: Optional[float] = None  # Exchange-reported session VWAP
    timestamp: datetime = field(default_factory=datetime.utcnow)
    source: str = "unknown"

    @property
    def change(self) -> float:
        return round(self.ltp - self.prev_close, 2)

    @property
    def change_pct(self) -> float:
        if not self.prev_close:
            return 0.0
        return round(((self.ltp - self.prev_close) / self.prev_close) * 100.0, 2)


TickCallback = Callable[[QuoteTick], Awaitable[None]]


class BaseBrokerProvider(ABC):
    """Unified interface implemented by AngelOneProvider, YFinanceProvider, and CompositeMarketDataRouter."""

    @abstractmethod
    async def initialize(self) -> None:
        """Authenticate and warm instrument symbol-to-token mappings."""

    @abstractmethod
    async def shutdown(self) -> None:
        """Gracefully close open WebSocket streams and HTTP sessions."""

    @abstractmethod
    async def get_quote(self, symbol: str) -> Optional[QuoteTick]:
        """Return the freshest available quote for an NSE equity or index."""

    @abstractmethod
    async def get_historical_candles(
        self,
        symbol: str,
        interval: str,
        start: datetime,
        end: datetime,
    ) -> List[OHLCVBar]:
        """
        Fetch OHLCV candles.
        Supported canonical intervals: '1m', '5m', '15m', '30m', '1h', '1d', '1wk'.
        """

    async def get_fundamentals(self, symbol: str) -> Dict[str, Any]:
        """Optional company fundamentals (P/E, ROE, market cap, sector)."""
        return {}

    async def start_live_stream(
        self,
        symbols: List[str],
        on_tick: TickCallback,
    ) -> None:
        """Start streaming live ticks for the given symbols."""
        raise NotImplementedError(f"{self.__class__.__name__} does not support live streaming.")

    async def stop_live_stream(self) -> None:
        """Stop active live tick streaming."""
        return None


from pydantic import BaseModel

class InstrumentMetadata(BaseModel):
    symbol: str
    exchange: str = "NSE"
    company_name: Optional[str] = None
    instrument_token: Optional[str] = None
    sector: Optional[str] = None
    cap_tier: str = "LARGE"
    lot_size: int = 1


MarketDataProvider = BaseBrokerProvider
CandleData = OHLCVBar
QuoteData = QuoteTick
