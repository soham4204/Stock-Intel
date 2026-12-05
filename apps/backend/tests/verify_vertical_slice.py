import asyncio
import json
from app.core.database import init_db, AsyncSessionLocal
from app.modules.market_data.service import MarketDataService
from app.modules.technical.indicators import TechnicalEngine
from app.modules.recommendations.service import MTMStrategyService
from app.modules.risk.position_sizing import RiskEngine
from app.integrations.brokers.yfinance_provider import YFinanceProvider

async def main():
    print("--> 1. Initializing DB Schema...")
    await init_db()

    async with AsyncSessionLocal() as session:
        market_svc = MarketDataService(session, YFinanceProvider())

        symbol = "RELIANCE"
        print(f"--> 2. Fetching & Ingesting historical candles for {symbol} (NSE)...")
        candles = await market_svc.sync_candles(symbol, timeframe="1d", period="1y")
        print(f"    Synced {len(candles)} candles. Latest Date: {candles[-1].timestamp.strftime('%Y-%m-%d')}, Close: INR {candles[-1].close}")

        print("--> 3. Computing Technical Indicators...")
        tech = TechnicalEngine.compute(candles)
        print(f"    Close: INR {tech.close}")
        print(f"    EMA 20: INR {tech.ema_20} | EMA 50: INR {tech.ema_50} | EMA 200: INR {tech.ema_200}")
        print(f"    RSI 14: {tech.rsi_14}")
        print(f"    ADX 14: {tech.adx_14}")
        print(f"    ATR 14: INR {tech.atr_14}")
        print(f"    MACD: {tech.macd} | Signal: {tech.macd_signal} | Hist: {tech.macd_histogram}")
        print(f"    Volume Ratio (vs 20d avg): {tech.volume_ratio}x")

        print("--> 4. Evaluating MTM-01 Strategy...")
        rec = MTMStrategyService.evaluate(symbol, tech, candles)
        print(f"    Signal: {rec.signal} (Score: {rec.setup_score}/100, Confidence: {rec.confidence})")
        print(f"    Entry Range: INR {rec.entry_low} - INR {rec.entry_high}")
        print(f"    Stop Loss: INR {rec.stop_loss}")
        print(f"    Target 1 (1:2 R:R): INR {rec.target_1} | Target 2 (1:3 R:R): INR {rec.target_2}")
        print("    Explainability Reasons:")
        for r in rec.reasons:
            print(f"      * {r}")

        print("--> 5. Running Risk Management & Position Sizing...")
        risk = RiskEngine.calculate_position(
            equity=100000.0,
            entry_price=rec.entry_high,
            stop_loss=rec.stop_loss,
            target_price=rec.target_1,
            risk_fraction=0.005 # 0.5%
        )
        print(f"    Approved: {risk.allowed}")
        print(f"    Suggested Quantity: {risk.quantity} shares")
        print(f"    Capital Required: INR {risk.capital_required:,.2f}")
        print(f"    Max Risk Amount: INR {risk.risk_amount:,.2f}")
        if risk.rejection_reason:
            print(f"    Rejection Reason: {risk.rejection_reason}")

        print("\n[SUCCESS] VERTICAL SLICE 1 VERIFIED END-TO-END SUCCESSFULLY!")

if __name__ == "__main__":
    asyncio.run(main())
