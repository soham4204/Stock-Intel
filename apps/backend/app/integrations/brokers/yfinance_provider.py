import asyncio
from datetime import datetime
from typing import List, Optional
import yfinance as yf
from app.integrations.brokers.base import MarketDataProvider, CandleData, QuoteData, InstrumentMetadata
from app.core.logging import logger
from app.core.exceptions import DataValidationError

class YFinanceProvider(MarketDataProvider):
    """Zero-cost market data provider using Yahoo Finance for Indian NSE equities."""

    def _normalize_symbol(self, symbol: str) -> str:
        s = symbol.strip().upper()
        # If it's a known index ticker, don't append .NS
        if s.startswith("^"):
            return s
        if s in ["NIFTY", "NIFTY50", "NIFTY 50"]:
            return "^NSEI"
        if s in ["BANKNIFTY", "BANK NIFTY"]:
            return "^NSEBANK"
        if s in ["INDIAVIX", "INDIA VIX"]:
            return "^INDIAVIX"
        if s in ["SENSEX", "BSESN"]:
            return "^BSESN"
        if not s.endswith(".NS") and not s.endswith(".BO"):
            return f"{s}.NS"
        return s

    @staticmethod
    def _clamp_period(interval: str, period: Optional[str]) -> str:
        """Yahoo rejects long windows on intraday intervals. Keep the call inside the free limit."""
        requested = period or "2y"
        if interval in ("1m",):
            return "5d"
        if interval in ("5m", "15m", "30m"):
            allowed = {"5d", "1mo", "60d"}
            return requested if requested in allowed else "60d"
        if interval in ("1h", "60m", "90m"):
            allowed = {"1mo", "3mo", "6mo", "1y", "60d", "730d"}
            return requested if requested in allowed else "60d"
        return requested

    def _strip_exchange(self, symbol: str) -> str:
        return symbol.replace(".NS", "").replace(".BO", "").strip().upper()

    async def get_instruments(self) -> List[InstrumentMetadata]:
        """Returns liquid Indian stocks (Expanded Nifty 50 constituents)."""
        nifty_core = [
            ("RELIANCE", "Reliance Industries Ltd", "Energy"),
            ("TCS", "Tata Consultancy Services Ltd", "Technology"),
            ("HDFCBANK", "HDFC Bank Ltd", "Financial Services"),
            ("ICICIBANK", "ICICI Bank Ltd", "Financial Services"),
            ("INFY", "Infosys Ltd", "Technology"),
            ("BHARTIARTL", "Bharti Airtel Ltd", "Telecommunications"),
            ("ITC", "ITC Ltd", "Consumer Goods"),
            ("SBIN", "State Bank of India", "Financial Services"),
            ("LICI", "Life Insurance Corporation of India", "Financial Services"),
            ("LT", "Larsen & Toubro Ltd", "Construction"),
            ("HINDUNILVR", "Hindustan Unilever Ltd", "Consumer Goods"),
            ("BAJFINANCE", "Bajaj Finance Ltd", "Financial Services"),
            ("MARUTI", "Maruti Suzuki India Ltd", "Automobile"),
            ("SUNPHARMA", "Sun Pharmaceutical Industries Ltd", "Healthcare"),
            ("BAJAJ-AUTO", "Bajaj Auto Ltd", "Automobile"),
            ("AXISBANK", "Axis Bank Ltd", "Financial Services"),
            ("KOTAKBANK", "Kotak Mahindra Bank Ltd", "Financial Services"),
            ("NTPC", "NTPC Ltd", "Utilities"),
            ("ONGC", "Oil & Natural Gas Corp Ltd", "Energy"),
            ("POWERGRID", "Power Grid Corp of India Ltd", "Utilities"),
            ("TITAN", "Titan Company Ltd", "Consumer Goods"),
            ("ADANIENT", "Adani Enterprises Ltd", "Metals & Mining"),
            ("TATASTEEL", "Tata Steel Ltd", "Metals & Mining"),
            ("ASIANPAINT", "Asian Paints Ltd", "Consumer Goods"),
            ("COALINDIA", "Coal India Ltd", "Energy"),
            ("BAJAJFINSV", "Bajaj Finserv Ltd", "Financial Services"),
            ("HCLTECH", "HCL Technologies Ltd", "Technology"),
            ("WIPRO", "Wipro Ltd", "Technology"),
            ("ULTRACEMCO", "UltraTech Cement Ltd", "Materials"),
            ("NESTLEIND", "Nestle India Ltd", "Consumer Goods"),
            ("JSWSTEEL", "JSW Steel Ltd", "Metals & Mining"),
            ("GRASIM", "Grasim Industries Ltd", "Materials"),
            ("TECHM", "Tech Mahindra Ltd", "Technology"),
            ("M&M", "Mahindra & Mahindra Ltd", "Automobile"),
            ("CIPLA", "Cipla Ltd", "Healthcare"),
            ("DRREDDY", "Dr. Reddy's Laboratories", "Healthcare"),
            ("HEROMOTOCO", "Hero MotoCorp Ltd", "Automobile"),
            ("EICHERMOT", "Eicher Motors Ltd", "Automobile"),
            ("BRITANNIA", "Britannia Industries Ltd", "Consumer Goods"),
            ("APOLLOHOSP", "Apollo Hospitals Enterprise", "Healthcare"),
            ("DIVISLAB", "Divi's Laboratories Ltd", "Healthcare"),
            ("TATACONSUM", "Tata Consumer Products", "Consumer Goods"),
            ("INDUSINDBK", "IndusInd Bank Ltd", "Financial Services"),
            ("BPCL", "Bharat Petroleum Corporation", "Energy"),
            ("SHRIRAMFIN", "Shriram Finance Ltd", "Financial Services"),
            ("BEL", "Bharat Electronics Ltd", "Capital Goods"),
            ("TRENT", "Trent Ltd", "Consumer Services"),
            ("HINDALCO", "Hindalco Industries Ltd", "Metals & Mining"),
            ("ADANIPORTS", "Adani Ports & SEZ Ltd", "Services"),
            ("SBILIFE", "SBI Life Insurance Company", "Financial Services")
        ]
        midcap_core = [
            ("PERSISTENT", "Persistent Systems Ltd", "Technology"),
            ("COFORGE", "Coforge Ltd", "Technology"),
            ("DIXON", "Dixon Technologies (India) Ltd", "Consumer Durables"),
            ("KPITTECH", "KPIT Technologies Ltd", "Technology"),
            ("POLYCAB", "Polycab India Ltd", "Capital Goods"),
            ("TATAELXSI", "Tata Elxsi Ltd", "Technology"),
            ("SUPREMEIND", "Supreme Industries Ltd", "Materials"),
            ("OBEROIRLTY", "Oberoi Realty Ltd", "Realty"),
            ("CUMMINSIND", "Cummins India Ltd", "Capital Goods"),
            ("ASTRAL", "Astral Ltd", "Materials"),
            ("FEDERALBNK", "The Federal Bank Ltd", "Financial Services"),
            ("IDFCFIRSTB", "IDFC First Bank Ltd", "Financial Services"),
            ("INDIANB", "Indian Bank", "Financial Services"),
            ("ASHOKLEY", "Ashok Leyland Ltd", "Automobile"),
            ("BHARATFORG", "Bharat Forge Ltd", "Automobile"),
            ("PIIND", "PI Industries Ltd", "Chemicals"),
            ("LUPIN", "Lupin Ltd", "Healthcare"),
            ("AUROPHARMA", "Aurobindo Pharma Ltd", "Healthcare"),
            ("ALKEM", "Alkem Laboratories Ltd", "Healthcare"),
            ("MAXHEALTH", "Max Healthcare Institute Ltd", "Healthcare"),
            ("MPHASIS", "Mphasis Ltd", "Technology"),
            ("LTTS", "L&T Technology Services Ltd", "Technology"),
            ("CONCOR", "Container Corporation of India", "Services"),
            ("VOLTAS", "Voltas Ltd", "Consumer Durables"),
            ("JUBLFOOD", "Jubilant FoodWorks Ltd", "Consumer Services"),
        ]
        smallcap_core = [
            ("CDSL", "Central Depository Services (India)", "Financial Services"),
            ("BSE", "BSE Ltd", "Financial Services"),
            ("ANGELONE", "Angel One Ltd", "Financial Services"),
            ("MCX", "Multi Commodity Exchange of India", "Financial Services"),
            ("CAMS", "Computer Age Management Services", "Financial Services"),
            ("SUZLON", "Suzlon Energy Ltd", "Capital Goods"),
            ("KPIL", "Kalpataru Projects International", "Construction"),
            ("KEC", "KEC International Ltd", "Construction"),
            ("CYIENT", "Cyient Ltd", "Technology"),
            ("ZENSARTECH", "Zensar Technologies Ltd", "Technology"),
            ("SONATSOFTW", "Sonata Software Ltd", "Technology"),
            ("RADICO", "Radico Khaitan Ltd", "Consumer Goods"),
            ("KAYNES", "Kaynes Technology India Ltd", "Capital Goods"),
            ("DATAPATTNS", "Data Patterns (India) Ltd", "Capital Goods"),
            ("AMBER", "Amber Enterprises India Ltd", "Consumer Durables"),
            ("BLUESTARCO", "Blue Star Ltd", "Consumer Durables"),
            ("DEEPAKNTR", "Deepak Nitrite Ltd", "Chemicals"),
            ("NAVINFLUOR", "Navin Fluorine International", "Chemicals"),
            ("LAURUSLABS", "Laurus Labs Ltd", "Healthcare"),
            ("ASTERDM", "Aster DM Healthcare Ltd", "Healthcare"),
            ("KARURVYSYA", "Karur Vysya Bank Ltd", "Financial Services"),
            ("RBLBANK", "RBL Bank Ltd", "Financial Services"),
            ("IEX", "Indian Energy Exchange Ltd", "Financial Services"),
            ("IRCTC", "Indian Railway Catering & Tourism", "Consumer Services"),
            ("NBCC", "NBCC (India) Ltd", "Construction"),
        ]
        all_rows = (
            [(sym, name, sec, "LARGE") for sym, name, sec in nifty_core]
            + [(sym, name, sec, "MID") for sym, name, sec in midcap_core]
            + [(sym, name, sec, "SMALL") for sym, name, sec in smallcap_core]
        )
        return [
            InstrumentMetadata(
                symbol=sym,
                exchange="NSE",
                company_name=name,
                sector=sec,
                cap_tier=tier,
                lot_size=1
            )
            for sym, name, sec, tier in all_rows
        ]

    async def get_historical_candles(
        self,
        symbol: str,
        interval: str = "1d",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        period: Optional[str] = "2y"
    ) -> List[CandleData]:
        loop = asyncio.get_event_loop()
        clean_sym = self._normalize_symbol(symbol)
        period = self._clamp_period(interval, period)

        def _fetch():
            ticker = yf.Ticker(clean_sym)
            if start_date and end_date:
                df = ticker.history(interval=interval, start=start_date, end=end_date, auto_adjust=False)
            else:
                df = ticker.history(interval=interval, period=period, auto_adjust=False)
            return df

        try:
            df = await loop.run_in_executor(None, _fetch)
        except Exception as e:
            logger.error(f"Error fetching historical data from YFinance for {symbol}: {e}")
            raise DataValidationError(f"Failed to fetch market data for {symbol}: {str(e)}")

        if df.empty:
            logger.warning(f"No candles returned for {symbol}")
            return []

        candles: List[CandleData] = []
        for index, row in df.iterrows():
            # Validate row integrity
            try:
                o, h, l, c = float(row["Open"]), float(row["High"]), float(row["Low"]), float(row["Close"])
            except (ValueError, TypeError):
                continue

            import math
            if math.isnan(o) or math.isnan(h) or math.isnan(l) or math.isnan(c):
                continue
            if h < l or o <= 0 or c <= 0 or h <= 0 or l <= 0:
                continue  # skip corrupted ticks

            v = int(row["Volume"]) if ("Volume" in row and not math.isnan(float(row["Volume"]))) else 0

            ts = index.to_pydatetime()
            candles.append(CandleData(
                timestamp=ts,
                open=round(o, 4),
                high=round(h, 4),
                low=round(l, 4),
                close=round(c, 4),
                volume=v
            ))

        return candles

    async def get_quote(self, symbol: str) -> QuoteData:
        loop = asyncio.get_event_loop()
        clean_sym = self._normalize_symbol(symbol)

        def _fetch():
            ticker = yf.Ticker(clean_sym)
            fast_info = ticker.fast_info
            return fast_info

        try:
            info = await loop.run_in_executor(None, _fetch)
            ltp = float(info.last_price)
            prev_close = float(info.previous_close) if info.previous_close else ltp
            change_pct = round(((ltp - prev_close) / prev_close) * 100.0, 2) if prev_close else 0.0

            return QuoteData(
                symbol=self._strip_exchange(symbol),
                ltp=round(ltp, 2),
                open=round(float(getattr(info, "open", ltp)), 2),
                high=round(float(getattr(info, "day_high", ltp)), 2),
                low=round(float(getattr(info, "day_low", ltp)), 2),
                close=round(prev_close, 2),
                volume=int(getattr(info, "last_volume", 0)),
                change_percent=change_pct,
                timestamp=datetime.utcnow()
            )
        except Exception as e:
            logger.error(f"Failed to fetch quote for {symbol}: {e}")
            raise DataValidationError(f"Could not retrieve quote for {symbol}: {str(e)}")

