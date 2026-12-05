from fastapi import APIRouter, HTTPException
from app.modules.fundamentals.service import FundamentalEngine, FundamentalMetrics

router = APIRouter(prefix="/analysis", tags=["Fundamentals"])

@router.get("/{symbol}/fundamental", response_model=FundamentalMetrics)
async def get_fundamental_analysis(symbol: str):
    try:
        return await FundamentalEngine.evaluate_symbol(symbol)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Fundamental analysis failed for {symbol}: {str(e)}")

