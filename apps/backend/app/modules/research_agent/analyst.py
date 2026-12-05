from typing import Dict, Any, List, Optional
from datetime import datetime
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.modules.market_data.service import MarketDataService
from app.modules.technical.indicators import TechnicalEngine
from app.modules.recommendations.service import MTMStrategyService
from app.modules.fundamentals.service import FundamentalEngine
from app.modules.ml.feature_pipeline import FeaturePipeline
from app.modules.ml.ranker import MLRankerEngine
from app.modules.ml.regime_classifier import MarketRegimeEngine
from app.modules.backtesting.engine import BacktestEngine
from app.modules.screener.service import ScreenerService
from app.modules.ml.train_ranker import load_meta
from app.modules.research_agent.narrator import narrate

class ResearchQueryRequest(BaseModel):
    query: str
    symbol: Optional[str] = None
    universe: Optional[str] = "NIFTY_CORE"

class ResearchResponse(BaseModel):
    query: str
    timestamp: datetime
    summary: str
    market_regime: str
    evidence_points: List[str]
    candidate_shortlist: List[Dict[str, Any]]
    risk_assessment: str
    disclaimer: str = "Quantitative decision support only. Not financial advice."
    narrator: str = "template"
    grounded: str = "fallback"
    model_version: Optional[str] = None

class AIResearchAnalyst:
    """Quantitative research agent executing multi-tool analysis workflows."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def answer_query(self, req: ResearchQueryRequest) -> ResearchResponse:
        market_svc = MarketDataService(self.session)
        query_lower = req.query.lower()

        # Step 1: Market Regime Analysis
        try:
            bench_candles = await market_svc.sync_candles("^NSEI", timeframe="1d", period="1y")
            regime = MarketRegimeEngine.evaluate_regime(bench_candles)
            regime_str = regime.regime
        except Exception:
            regime_str = "RANGEBOUND"

        evidence: List[str] = []
        shortlist: List[Dict[str, Any]] = []

        # Case A: Specific Stock Analysis (e.g. "analyze TCS" or symbol provided)
        target_symbol = req.symbol
        if not target_symbol:
            instruments = await market_svc.provider.get_instruments()
            for inst in instruments:
                if inst.symbol.lower() in query_lower:
                    target_symbol = inst.symbol
                    break
                if inst.company_name:
                    first_word = inst.company_name.split()[0].lower()
                    if len(first_word) > 3 and first_word in query_lower:
                        target_symbol = inst.symbol
                        break

        if target_symbol:
            target_symbol = target_symbol.upper()
            candles = await market_svc.sync_candles(target_symbol, timeframe="1d", period="1y")
            tech = TechnicalEngine.compute(candles)
            rec = MTMStrategyService.evaluate(target_symbol, tech, candles)
            fund = await FundamentalEngine.evaluate_symbol(target_symbol)
            features = FeaturePipeline.extract_features(candles)
            ml_pred = MLRankerEngine.predict_rank(target_symbol, features) if features else None

            evidence.append(f"Technical Setup Score: {rec.setup_score}/100 (Signal: {rec.signal})")
            evidence.append(f"Fundamental Investment Quality: {fund.quality_score}/100 ({fund.quality_rating})")
            if ml_pred:
                evidence.append(f"ML 10-day Win Probability: {int(ml_pred.win_probability * 100)}% (Expected Return: +{ml_pred.expected_return_10d}%)")
            for r in rec.reasons[:3]:
                evidence.append(f"Technical: {r}")
            for fr in fund.summary_reasons[:2]:
                evidence.append(f"Fundamental: {fr}")

            shortlist.append({
                "symbol": target_symbol,
                "price": tech.close,
                "signal": rec.signal,
                "setup_score": rec.setup_score,
                "quality_score": fund.quality_score,
                "entry": f"INR {rec.entry_low} - {rec.entry_high}",
                "stop_loss": f"INR {rec.stop_loss}",
                "target": f"INR {rec.target_1}",
                "pe_ratio": fund.pe_ratio,
                "debt_to_equity": fund.debt_to_equity
            })

            summary = (
                f"Quantitative evaluation for {target_symbol} yields a {rec.signal} signal with a Setup Score of "
                f"{rec.setup_score}/100 and a Fundamental Quality Score of {fund.quality_score}/100. "
                f"The stock is operating in a {regime_str} market environment with recommended stop loss at INR {rec.stop_loss}."
            )
            risk_assessment = (
                f"Stop-loss is structured at 2.0x ATR (INR {rec.stop_loss}), ensuring a disciplined 1:2 risk/reward ratio. "
                f"Maximum recommended portfolio risk allocation is 0.5%."
            )

        # Case B: Multi-stock screening query (e.g. "find top swing stocks")
        else:
            screener = ScreenerService(self.session)
            scan_res = await screener.screen_universe(strategy="swing_momentum", min_setup_score=60.0)
            candidates = scan_res.get("candidates", [])[:5]

            for c in candidates:
                shortlist.append({
                    "symbol": c["symbol"],
                    "price": c["close"],
                    "signal": c["signal"],
                    "setup_score": c["setup_score"],
                    "entry": f"INR {c['proposal']['entry']['low']} - {c['proposal']['entry']['high']}",
                    "stop_loss": f"INR {c['proposal']['stop_loss']}",
                    "target": f"INR {c['proposal']['targets'][0]}"
                })
                evidence.append(f"{c['symbol']}: Score {c['setup_score']} - {c['reasons'][0] if c.get('reasons') else ''}")

            summary = (
                f"Screened {scan_res.get('total_scanned', 10)} liquid Indian equities in a {regime_str} regime. "
                f"Identified {len(shortlist)} candidates meeting strict MTM-01 trend, momentum, and volume parameters."
            )
            risk_assessment = (
                f"Maintain strict diversification: max 5 concurrent positions with no more than 25% exposure per sector. "
                f"Do not chase extended prices above the defined entry bounds."
            )

        meta = load_meta()
        facts = {
            "market_regime": regime_str,
            "delayed": True,
            "data_source": "yahoo",
            "evidence": evidence,
            "shortlist": shortlist,
            "risk_assessment": risk_assessment,
            "lightgbm": {
                "model_version": meta.get("model_version"),
                "oos_ic": meta.get("oos_ic"),
                "oos_auc": meta.get("oos_auc"),
                "oos_top_decile_precision": meta.get("oos_top_decile_precision"),
            },
        }
        spoken = narrate(req.query, facts, summary)
        return ResearchResponse(
            query=req.query,
            timestamp=datetime.utcnow(),
            summary=spoken["summary"],
            market_regime=regime_str,
            evidence_points=evidence,
            candidate_shortlist=shortlist,
            risk_assessment=risk_assessment,
            narrator=spoken["narrator"],
            grounded=spoken["grounded"],
            model_version=meta.get("model_version"),
        )

