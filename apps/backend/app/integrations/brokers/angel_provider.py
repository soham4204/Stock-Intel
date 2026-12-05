from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
import pyotp
from SmartApi.smartConnect import SmartConnect
from SmartApi.smartWebSocketV2 import SmartWebSocketV2

from app.config import settings
from app.integrations.brokers.base import (
    BaseBrokerProvider,
    OHLCVBar,
    QuoteTick,
    TickCallback,
)

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))

SCRIP_MASTER_URLS = [
    "https://margincalculator.angelone.in/OpenAPI_File/files/OpenAPIScripMaster.json",
    "https://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.json",
]

# Canonical StockIntel index tickers -> (Angel One NSE Index Token, Display Name)
INDEX_TOKEN_MAP: Dict[str, Tuple[str, str]] = {
    "^NSEI": ("99926000", "Nifty 50"),
    "^NSEBANK": ("99926009", "Nifty Bank"),
    "^INDIAVIX": ("99926017", "India VIX"),
    "^CNXIT": ("99926008", "Nifty IT"),
    "^CNXAUTO": ("99926013", "Nifty Auto"),
    "^CNXPHARMA": ("99926014", "Nifty Pharma"),
    "^CNXFMCG": ("99926011", "Nifty FMCG"),
    "^CNXMETAL": ("99926015", "Nifty Metal"),
}

# Canonical interval -> (SmartAPI interval string, max days allowed per REST call)
INTERVAL_CONFIG: Dict[str, Tuple[str, int]] = {
    "1m": ("ONE_MINUTE", 30),
    "3m": ("THREE_MINUTE", 60),
    "5m": ("FIVE_MINUTE", 90),
    "10m": ("TEN_MINUTE", 90),
    "15m": ("FIFTEEN_MINUTE", 180),
    "30m": ("THIRTY_MINUTE", 180),
    "1h": ("ONE_HOUR", 365),
    "1d": ("ONE_DAY", 2000),
}


class AngelOneProvider(BaseBrokerProvider):
    """
    Zero-cost live tick and historical intraday/daily provider via Angel One SmartAPI.
    Handles automated pyotp TOTP login, local scrip master caching, chunked candle
    history, and threaded SmartWebSocketV2 streaming bridged to asyncio.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        client_id: Optional[str] = None,
        password: Optional[str] = None,
        totp_secret: Optional[str] = None,
        cache_dir: str = "data",
    ) -> None:
        self.api_key = api_key or getattr(settings, "ANGEL_API_KEY", "")
        self.client_id = client_id or getattr(settings, "ANGEL_CLIENT_ID", "")
        self.password = password or getattr(settings, "ANGEL_PASSWORD", "")
        self.totp_secret = totp_secret or getattr(settings, "ANGEL_TOTP_SECRET", "")

        self.cache_path = Path(cache_dir) / "angel_scrip_master.json"
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)

        self._smart_api: Optional[SmartConnect] = None
        self._jwt_token: Optional[str] = None
        self._refresh_token: Optional[str] = None
        self._feed_token: Optional[str] = None
        self._session_date: Optional[str] = None

        # Symbol lookup tables: "RELIANCE" -> ("2885", "RELIANCE-EQ")
        self._symbol_to_token: Dict[str, Tuple[str, str]] = {}
        self._token_to_symbol: Dict[str, str] = {}

        # Pacing semaphore to stay comfortably under Angel One's 3 req/sec historical rate limit
        self._rest_semaphore = asyncio.Semaphore(2)
        self._last_rest_call = 0.0
        self._auth_lock = asyncio.Lock()

        # WebSocket v2 state
        self._sws: Optional[SmartWebSocketV2] = None
        self._ws_thread: Optional[threading.Thread] = None
        self._ws_stop_event = threading.Event()
        self._subscribed_symbols: List[str] = []
        self._on_tick_cb: Optional[TickCallback] = None
        self._event_loop: Optional[asyncio.AbstractEventLoop] = None

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.client_id and self.password and self.totp_secret)

    # ------------------------------------------------------------------
    # Authentication & Scrip Master Initialization
    # ------------------------------------------------------------------

    async def initialize(self) -> None:
        if not self.is_configured:
            logger.warning("AngelOneProvider credentials missing; provider disabled.")
            return

        await self.ensure_session()
        await self._load_scrip_master()

    async def ensure_session(self) -> None:
        """Authenticate or refresh daily JWT/FeedToken using pyotp."""
        today_ist = datetime.now(IST).strftime("%Y-%m-%d")
        if self._smart_api and self._jwt_token and self._session_date == today_ist:
            return

        async with self._auth_lock:
            # Double-check inside lock
            if self._smart_api and self._jwt_token and self._session_date == today_ist:
                return

            def _login_sync() -> Tuple[SmartConnect, str, str, str]:
                client = SmartConnect(api_key=self.api_key)
                totp_code = pyotp.TOTP(self.totp_secret).now()
                resp = client.generateSession(
                    clientCode=self.client_id,
                    password=self.password,
                    totp=totp_code,
                )
                if not resp or not resp.get("status"):
                    raise RuntimeError(f"Angel One generateSession failed: {resp}")

                data = resp["data"]
                jwt_tok = data["jwtToken"]
                # SmartConnect returns 'Bearer <token>' in some SDK builds; SmartWebSocketV2 expects raw or bearer-compatible token
                clean_jwt = jwt_tok.replace("Bearer ", "").strip()
                ref_tok = data.get("refreshToken", "")
                feed_tok = client.getfeedToken()
                return client, clean_jwt, ref_tok, feed_tok

            self._smart_api, self._jwt_token, self._refresh_token, self._feed_token = (
                await asyncio.to_thread(_login_sync)
            )
            self._session_date = today_ist
            logger.info("AngelOneProvider authenticated successfully for %s", today_ist)

    async def _load_scrip_master(self, force_refresh: bool = False) -> None:
        """Load NSE equity & index tokens from local 24h cache or remote ScripMaster."""
        # Seed static index tokens first
        for idx_symbol, (token, name) in INDEX_TOKEN_MAP.items():
            self._symbol_to_token[idx_symbol] = (token, name)
            self._token_to_symbol[token] = idx_symbol

        use_cache = False
        if self.cache_path.exists() and not force_refresh:
            age_seconds = time.time() - self.cache_path.stat().st_mtime
            if age_seconds < 86400:  # 24 hours
                use_cache = True

        raw_records: List[Dict[str, Any]] = []
        if use_cache:
            try:
                raw_records = await asyncio.to_thread(
                    lambda: json.loads(self.cache_path.read_text(encoding="utf-8"))
                )
            except Exception as exc:
                logger.warning("Corrupt scrip master cache (%s); re-downloading.", exc)
                use_cache = False

        if not use_cache:
            raw_records = await self._download_scrip_master()
            if raw_records:
                # Persist only NSE EQ / Index rows so disk cache stays ~1.5 MB instead of 37 MB
                filtered = [
                    r
                    for r in raw_records
                    if r.get("exch_seg") == "NSE"
                    and (
                        str(r.get("symbol", "")).endswith("-EQ")
                        or r.get("instrumenttype") == "AMXIDX"
                    )
                ]
                await asyncio.to_thread(
                    lambda: self.cache_path.write_text(
                        json.dumps(filtered), encoding="utf-8"
                    )
                )
                raw_records = filtered

        for row in raw_records:
            if row.get("exch_seg") != "NSE":
                continue
            trading_sym = str(row.get("symbol", ""))
            token = str(row.get("token", ""))
            if not token:
                continue

            if trading_sym.endswith("-EQ"):
                base_sym = trading_sym[:-3].upper()
                self._symbol_to_token[base_sym] = (token, trading_sym)
                self._token_to_symbol[token] = base_sym

        logger.info("Loaded %d NSE symbol tokens into AngelOneProvider.", len(self._symbol_to_token))

    async def _download_scrip_master(self) -> List[Dict[str, Any]]:
        """Stream OpenAPIScripMaster.json with retry across mirror URLs."""
        for url in SCRIP_MASTER_URLS:
            for attempt in range(1, 3):
                try:
                    async with httpx.AsyncClient(timeout=45.0, http2=False) as client:
                        resp = await client.get(url)
                        resp.raise_for_status()
                        return resp.json()
                except Exception as exc:
                    logger.warning(
                        "ScripMaster fetch attempt %d from %s failed: %s",
                        attempt,
                        url,
                        exc,
                    )
                    await asyncio.sleep(1.5 * attempt)
        return []

    async def resolve_symbol(self, symbol: str) -> Optional[Tuple[str, str]]:
        """Resolve 'RELIANCE' or 'RELIANCE.NS' to ('2885', 'RELIANCE-EQ')."""
        clean = symbol.upper().replace(".NS", "").replace(".BO", "").strip()
        if clean in self._symbol_to_token:
            return self._symbol_to_token[clean]

        # Fallback: query SmartAPI searchScrip dynamically
        await self.ensure_session()
        if not self._smart_api:
            return None

        def _search() -> Optional[Tuple[str, str]]:
            res = self._smart_api.searchScrip("NSE", clean)
            if res and res.get("status") and res.get("data"):
                for item in res["data"]:
                    tsym = item.get("tradingsymbol", "")
                    if tsym == f"{clean}-EQ":
                        return str(item["symboltoken"]), tsym
            return None

        resolved = await asyncio.to_thread(_search)
        if resolved:
            self._symbol_to_token[clean] = resolved
            self._token_to_symbol[resolved[0]] = clean
        return resolved

    # ------------------------------------------------------------------
    # REST Market Data (Quotes & Chunked Historical Candles)
    # ------------------------------------------------------------------

    async def _throttled_call(self, fn: Any, *args: Any, **kwargs: Any) -> Any:
        """Execute blocking SmartConnect call in threadpool with 350ms pacing."""
        await self.ensure_session()
        async with self._rest_semaphore:
            elapsed = time.monotonic() - self._last_rest_call
            if elapsed < 0.35:
                await asyncio.sleep(0.35 - elapsed)
            result = await asyncio.to_thread(fn, *args, **kwargs)
            self._last_rest_call = time.monotonic()
            return result

    async def get_quote(self, symbol: str) -> Optional[QuoteTick]:
        resolved = await self.resolve_symbol(symbol)
        if not resolved or not self._smart_api:
            return None

        token, _ = resolved
        clean_sym = symbol.upper().replace(".NS", "").strip()

        try:
            resp = await self._throttled_call(
                self._smart_api.getMarketData,
                "FULL",
                {"NSE": [token]},
            )
            if not resp or not resp.get("status"):
                return None

            fetched = resp.get("data", {}).get("fetched", [])
            if not fetched:
                return None

            item = fetched[0]
            return QuoteTick(
                symbol=clean_sym,
                ltp=float(item.get("ltp", 0.0)),
                open=float(item.get("open", 0.0)),
                high=float(item.get("high", 0.0)),
                low=float(item.get("low", 0.0)),
                prev_close=float(item.get("close", 0.0)),
                volume=int(item.get("tradeVolume", 0)),
                last_traded_qty=int(item.get("lastTradeQty", 0)),
                avg_traded_price=float(item.get("avgPrice", 0.0)) or None,
                timestamp=datetime.now(IST),
                source="angel_rest",
            )
        except Exception as exc:
            logger.error("AngelOneProvider.get_quote(%s) failed: %s", symbol, exc)
            return None

    async def get_historical_candles(
        self,
        symbol: str,
        interval: str,
        start: datetime,
        end: datetime,
    ) -> List[OHLCVBar]:
        resolved = await self.resolve_symbol(symbol)
        if not resolved or not self._smart_api:
            return []

        cfg = INTERVAL_CONFIG.get(interval)
        if not cfg:
            raise ValueError(f"Unsupported Angel One interval: {interval}")

        angel_interval, max_days = cfg
        token, _ = resolved
        clean_sym = symbol.upper().replace(".NS", "").strip()

        start_ist = start.astimezone(IST) if start.tzinfo else start.replace(tzinfo=IST)
        end_ist = end.astimezone(IST) if end.tzinfo else end.replace(tzinfo=IST)

        # Split date range into compliant chunks
        chunks: List[Tuple[datetime, datetime]] = []
        cursor = start_ist
        while cursor < end_ist:
            chunk_end = min(cursor + timedelta(days=max_days), end_ist)
            chunks.append((cursor, chunk_end))
            cursor = chunk_end + timedelta(minutes=1)

        bars: List[OHLCVBar] = []
        for c_start, c_end in chunks:
            params = {
                "exchange": "NSE",
                "symboltoken": token,
                "interval": angel_interval,
                "fromdate": c_start.strftime("%Y-%m-%d %H:%M"),
                "todate": c_end.strftime("%Y-%m-%d %H:%M"),
            }
            try:
                resp = await self._throttled_call(self._smart_api.getCandleData, params)
                if not resp or not resp.get("status") or not resp.get("data"):
                    continue

                for row in resp["data"]:
                    # Row format: ["2026-12-03T09:15:00+05:30", open, high, low, close, volume]
                    ts = datetime.fromisoformat(row[0])
                    bars.append(
                        OHLCVBar(
                            symbol=clean_sym,
                            timestamp=ts,
                            open=float(row[1]),
                            high=float(row[2]),
                            low=float(row[3]),
                            close=float(row[4]),
                            volume=int(row[5]),
                        )
                    )
            except Exception as exc:
                logger.error(
                    "AngelOneProvider.get_historical_candles(%s, %s..%s) failed: %s",
                    symbol,
                    c_start,
                    c_end,
                    exc,
                )

        # Deduplicate & sort chronologically
        dedup = {b.timestamp: b for b in bars}
        return [dedup[ts] for ts in sorted(dedup.keys())]

    # ------------------------------------------------------------------
    # SmartWebSocketV2 Live Tick Streaming
    # ------------------------------------------------------------------

    async def start_live_stream(
        self,
        symbols: List[str],
        on_tick: TickCallback,
    ) -> None:
        await self.initialize()
        if not self._jwt_token or not self._feed_token:
            raise RuntimeError("Cannot start WebSocket stream: Angel One session uninitialized.")

        self._event_loop = asyncio.get_running_loop()
        self._on_tick_cb = on_tick
        self._subscribed_symbols = symbols
        self._ws_stop_event.clear()

        tokens: List[str] = []
        for sym in symbols:
            resolved = await self.resolve_symbol(sym)
            if resolved:
                tokens.append(resolved[0])

        if not tokens:
            logger.warning("No valid Angel One tokens resolved for WebSocket subscription.")
            return

        if self._ws_thread and self._ws_thread.is_alive():
            logger.info("SmartWebSocketV2 thread already running.")
            return

        self._ws_thread = threading.Thread(
            target=self._run_websocket_worker,
            args=(tokens,),
            name="angel-ws-v2",
            daemon=True,
        )
        self._ws_thread.start()
        logger.info("Started SmartWebSocketV2 stream for %d instruments.", len(tokens))

    def _run_websocket_worker(self, tokens: List[str]) -> None:
        """Background thread running SmartWebSocketV2 with auto-reconnect."""
        correlation_id = "stockintel_stream_1"
        # Mode 2 = Quote (includes LTP, OHLC, Volume, Avg Traded Price, Prev Close)
        subscription_mode = 2
        token_groups = [{"exchangeType": 1, "tokens": tokens}]

        backoff = 2.0
        while not self._ws_stop_event.is_set():
            try:
                sws = SmartWebSocketV2(
                    auth_token=self._jwt_token,
                    api_key=self.api_key,
                    client_code=self.client_id,
                    feed_token=self._feed_token,
                )
                self._sws = sws

                def on_open(wsapp: Any) -> None:
                    nonlocal backoff
                    backoff = 2.0
                    logger.info("SmartWebSocketV2 connected; subscribing to %d tokens.", len(tokens))
                    sws.subscribe(correlation_id, subscription_mode, token_groups)

                def on_data(wsapp: Any, message: Dict[str, Any]) -> None:
                    tick = self._normalize_ws_packet(message)
                    if tick and self._on_tick_cb and self._event_loop:
                        asyncio.run_coroutine_threadsafe(
                            self._on_tick_cb(tick),
                            self._event_loop,
                        )

                def on_error(wsapp: Any, error: Any) -> None:
                    logger.error("SmartWebSocketV2 error: %s", error)

                def on_close(wsapp: Any, *args: Any) -> None:
                    logger.warning("SmartWebSocketV2 connection closed.")

                sws.on_open = on_open
                sws.on_data = on_data
                sws.on_error = on_error
                sws.on_close = on_close

                sws.connect()
            except Exception as exc:
                logger.error("SmartWebSocketV2 worker exception: %s", exc)

            if not self._ws_stop_event.is_set():
                time.sleep(backoff)
                backoff = min(backoff * 2.0, 30.0)

    def _normalize_ws_packet(self, msg: Dict[str, Any]) -> Optional[QuoteTick]:
        """Convert SmartWebSocketV2 binary-decoded dict (prices in paise) to QuoteTick."""
        token = str(msg.get("token", "")).strip('"')
        symbol = self._token_to_symbol.get(token)
        if not symbol:
            return None

        # Angel One WebSocket v2 reports equity/index prices in paise (divide by 100)
        ltp_paise = msg.get("last_traded_price", 0)
        if not ltp_paise:
            return None

        exch_ts_ms = msg.get("exchange_timestamp")
        ts = (
            datetime.fromtimestamp(exch_ts_ms / 1000.0, tz=IST)
            if exch_ts_ms
            else datetime.now(IST)
        )

        atp_paise = msg.get("average_traded_price", 0)

        return QuoteTick(
            symbol=symbol,
            ltp=round(ltp_paise / 100.0, 2),
            open=round(msg.get("open_price_of_the_day", 0) / 100.0, 2),
            high=round(msg.get("high_price_of_the_day", 0) / 100.0, 2),
            low=round(msg.get("low_price_of_the_day", 0) / 100.0, 2),
            prev_close=round(msg.get("closed_price", 0) / 100.0, 2),
            volume=int(msg.get("volume_trade_for_the_day", 0)),
            last_traded_qty=int(msg.get("last_traded_quantity", 0)),
            avg_traded_price=round(atp_paise / 100.0, 2) if atp_paise else None,
            timestamp=ts,
            source="angel_ws",
        )

    async def stop_live_stream(self) -> None:
        self._ws_stop_event.set()
        if self._sws:
            try:
                await asyncio.to_thread(self._sws.close_connection)
            except Exception as exc:
                logger.debug("Ignoring close_connection error: %s", exc)
            self._sws = None

    async def shutdown(self) -> None:
        await self.stop_live_stream()
        if self._smart_api and self.client_id:
            try:
                await asyncio.to_thread(self._smart_api.terminateSession, self.client_id)
            except Exception:
                pass