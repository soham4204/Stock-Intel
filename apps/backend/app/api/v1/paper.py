from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Dict, Any
from app.core.database import get_db
from app.modules.paper_trading.service import PaperBrokerService
from app.modules.paper_trading.broker import OrderRequest, OrderResponse

router = APIRouter(prefix="/paper", tags=["Paper Trading"])

@router.get("/portfolio")
async def get_default_portfolio(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    broker = PaperBrokerService(db)
    portfolio = await broker.get_or_create_default_portfolio()
    positions = await broker.get_positions(portfolio.id)
    balances = await broker.get_account_balance(portfolio.id)
    return {
        "portfolio_id": portfolio.id,
        "name": portfolio.name,
        "balances": balances,
        "positions": positions
    }

@router.get("/journal")
async def get_paper_journal(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    broker = PaperBrokerService(db)
    portfolio = await broker.get_or_create_default_portfolio()
    return await broker.get_trade_journal(portfolio.id)

@router.post("/orders", response_model=OrderResponse)
async def submit_paper_order(order: OrderRequest, db: AsyncSession = Depends(get_db)):
    broker = PaperBrokerService(db)
    try:
        return await broker.submit_order(order)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

