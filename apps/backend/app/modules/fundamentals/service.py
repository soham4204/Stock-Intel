from typing import Dict, Any, Optional
from pydantic import BaseModel
import yfinance as yf
from datetime import datetime
import asyncio
from app.core.logging import logger

class FundamentalMetrics(BaseModel):
    symbol: str
    pe_ratio: Optional[float] = None
    pb_ratio: Optional[float] = None
    debt_to_equity: Optional[float] = None
    roe: Optional[float] = None
    roce: Optional[float] = None
    profit_margin_pct: Optional[float] = None
    revenue_growth_pct: Optional[float] = None
    dividend_yield_pct: Optional[float] = None
    quality_score: float # 0 to 100
    quality_rating: str  # STRONG, MODERATE, WEAK
    summary_reasons: list[str]

class FundamentalEngine:
    """Evaluates institutional investment quality using point-in-time fundamentals."""

    @classmethod
    async def evaluate_symbol(cls, symbol: str) -> FundamentalMetrics:
        clean_sym = symbol.strip().upper()
        if not clean_sym.endswith(".NS") and not clean_sym.endswith(".BO"):
            clean_sym = f"{clean_sym}.NS"

        loop = asyncio.get_event_loop()

        def _fetch():
            ticker = yf.Ticker(clean_sym)
            return ticker.info

        try:
            info = await loop.run_in_executor(None, _fetch)
        except Exception as e:
            logger.warning(f"Could not fetch fundamental info for {symbol}: {e}")
            info = {}

        # Extract core ratios safely
        pe = info.get("trailingPE") or info.get("forwardPE")
        pb = info.get("priceToBook")
        debt_to_equity = info.get("debtToEquity")
        if debt_to_equity is not None:
            debt_to_equity = round(float(debt_to_equity) / 100.0, 2) if debt_to_equity > 10 else round(float(debt_to_equity), 2)
        roe = info.get("returnOnEquity")
        if roe is not None:
            roe = round(float(roe) * 100.0, 2)
        profit_margin = info.get("profitMargins")
        if profit_margin is not None:
            profit_margin = round(float(profit_margin) * 100.0, 2)
        rev_growth = info.get("revenueGrowth")
        if rev_growth is not None:
            rev_growth = round(float(rev_growth) * 100.0, 2)
        div_yield = info.get("dividendYield")
        if div_yield is not None:
            div_yield = round(float(div_yield) * 100.0, 2)

        # Factor Scoring (Investment Quality Score 0-100)
        score = 0.0
        reasons = []

        # 1. Profitability (Weight: 25%)
        if roe is not None and roe >= 15.0:
            score += 25.0
            reasons.append(f"Strong ROE of {roe}% (> 15% benchmark)")
        elif roe is not None and roe >= 10.0:
            score += 15.0
            reasons.append(f"Moderate ROE of {roe}%")
        else:
            score += 8.0

        # 2. Financial Health / Solvency (Weight: 25%)
        if debt_to_equity is not None:
            if debt_to_equity < 0.5:
                score += 25.0
                reasons.append(f"Low Debt-to-Equity of {debt_to_equity} (prudent leverage)")
            elif debt_to_equity <= 1.0:
                score += 18.0
                reasons.append(f"Manageable Debt-to-Equity of {debt_to_equity}")
            else:
                score += 5.0
                reasons.append(f"High Debt-to-Equity of {debt_to_equity} (leveraged)")
        else:
            score += 15.0

        # 3. Growth (Weight: 20%)
        if rev_growth is not None and rev_growth > 10.0:
            score += 20.0
            reasons.append(f"Revenue expansion of +{rev_growth}% YoY")
        elif rev_growth is not None and rev_growth > 0:
            score += 12.0
        else:
            score += 8.0

        # 4. Valuation / Multiples (Weight: 20%)
        if pe is not None:
            if 0 < pe <= 25.0:
                score += 20.0
                reasons.append(f"Attractive P/E valuation at {round(pe, 1)}x")
            elif 25.0 < pe <= 45.0:
                score += 14.0
                reasons.append(f"Fair P/E valuation at {round(pe, 1)}x")
            else:
                score += 8.0
        else:
            score += 12.0

        # 5. Margins (Weight: 10%)
        if profit_margin is not None and profit_margin >= 10.0:
            score += 10.0
            reasons.append(f"Healthy net margin of {profit_margin}%")
        elif profit_margin is not None:
            score += 5.0
        else:
            score += 5.0

        final_score = round(min(100.0, score), 1)
        if final_score >= 75.0:
            rating = "STRONG"
        elif final_score >= 55.0:
            rating = "MODERATE"
        else:
            rating = "WEAK"

        return FundamentalMetrics(
            symbol=symbol.replace(".NS", "").replace(".BO", "").upper(),
            pe_ratio=round(pe, 2) if pe else None,
            pb_ratio=round(pb, 2) if pb else None,
            debt_to_equity=debt_to_equity,
            roe=roe,
            roce=roe, # Proxy if ROCE not independently split
            profit_margin_pct=profit_margin,
            revenue_growth_pct=rev_growth,
            dividend_yield_pct=div_yield,
            quality_score=final_score,
            quality_rating=rating,
            summary_reasons=reasons
        )

