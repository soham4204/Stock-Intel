import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from app.modules.market_data.service import MarketDataService
from app.modules.technical.indicators import TechnicalEngine
from app.modules.recommendations.service import MTMStrategyService, RecommendationResult
from app.modules.recommendations.intraday import IntradayPlaybook
from app.modules.risk.position_sizing import RiskEngine
from app.integrations.brokers.yfinance_provider import YFinanceProvider
from app.core.logging import logger

class ScreenerCandidate(BaseModel if False else object):
    pass

class ScreenerService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.market_service = MarketDataService(session, YFinanceProvider())

    async def screen_universe(
        self,
        symbols: Optional[List[str]] = None,
        strategy: str = "swing_momentum",
        min_price: float = 50.0,
        min_setup_score: float = 60.0,
        portfolio_equity: float = 100000.0,
        sectors: Optional[List[str]] = None,
        signal_filter: Optional[str] = None,
        cap_tier: Optional[str] = "LARGE",
    ) -> Dict[str, Any]:
        instruments = await self.market_service.provider.get_instruments()
        sector_map = {i.symbol: (i.sector or "Other") for i in instruments}
        tier_map = {i.symbol: getattr(i, "cap_tier", "LARGE") for i in instruments}

        if not symbols:
            filtered_insts = instruments
            if cap_tier and cap_tier.upper() != "ALL":
                filtered_insts = [i for i in filtered_insts if getattr(i, "cap_tier", "LARGE").upper() == cap_tier.upper()]
            if sectors:
                allowed = {s.lower() for s in sectors}
                filtered_insts = [i for i in filtered_insts if (i.sector or "Other").lower() in allowed]
            symbols = [i.symbol for i in filtered_insts]

        is_intraday = strategy == "intraday_orb"
        tf = "5m" if is_intraday else "1d"
        period = "5d" if is_intraday else "1y"
        min_rr = 1.5 if is_intraday else 2.0

        async def _scan_one(symbol: str) -> Optional[Dict[str, Any]]:
            try:
                candles = await MarketDataService.fetch_candles_cached(
                    self.market_service.provider, symbol, timeframe=tf, period=period
                )
                if len(candles) < (20 if is_intraday else 30):
                    return None

                tech = TechnicalEngine.compute(candles)
                if not tech or tech.close < min_price:
                    return None

                if is_intraday:
                    rec: RecommendationResult = IntradayPlaybook.evaluate(symbol, candles)
                else:
                    rec = MTMStrategyService.evaluate(symbol, tech, candles)

                if rec.setup_score < min_setup_score:
                    return None
                if signal_filter and signal_filter.upper() != "ALL" and rec.signal != signal_filter.upper():
                    return None

                pos_size = RiskEngine.calculate_position(
                    equity=portfolio_equity,
                    entry_price=rec.entry_high,
                    stop_loss=rec.stop_loss,
                    target_price=rec.target_1,
                    min_risk_reward=min_rr,
                )

                return {
                    "symbol": symbol,
                    "sector": sector_map.get(symbol, "Other"),
                    "cap_tier": tier_map.get(symbol, "LARGE"),
                    "timeframe": tf,
                    "close": tech.close,
                    "signal": rec.signal,
                    "setup_score": rec.setup_score,
                    "quality_score": rec.quality_score,
                    "technical_indicators": {
                        "rsi_14": tech.rsi_14,
                        "ema_20": tech.ema_20,
                        "ema_50": tech.ema_50,
                        "ema_200": tech.ema_200,
                        "macd": tech.macd,
                        "adx_14": tech.adx_14,
                        "atr_14": tech.atr_14,
                        "volume_ratio": tech.volume_ratio,
                    },
                    "proposal": {
                        "entry": {"low": rec.entry_low, "high": rec.entry_high},
                        "stop_loss": rec.stop_loss,
                        "targets": [rec.target_1, rec.target_2],
                        "risk_reward": rec.risk_reward,
                        "suggested_quantity": pos_size.quantity if pos_size.allowed else 0,
                        "capital_required": pos_size.capital_required if pos_size.allowed else 0.0,
                    },
                    "reasons": rec.reasons,
                    "confidence": rec.confidence,
                }
            except Exception as e:
                logger.error(f"Error screening symbol {symbol}: {e}")
                return None

        raw_results = await asyncio.gather(*[_scan_one(sym) for sym in symbols])
        candidates = [r for r in raw_results if r is not None]

        # Sort candidates descending by setup_score
        candidates.sort(key=lambda x: x["setup_score"], reverse=True)

        return {
            "status": "completed",
            "as_of": datetime.utcnow().isoformat(),
            "strategy": strategy,
            "total_scanned": len(symbols),
            "candidates_count": len(candidates),
            "candidates": candidates
        }

