from typing import List
from app.integrations.brokers.yfinance_provider import YFinanceProvider


async def get_curated_100_symbols() -> List[str]:
    """Return the 100 curated NSE equity symbols (Large + Mid + Small)."""
    instruments = await YFinanceProvider().get_instruments()
    return [inst.symbol for inst in instruments]
