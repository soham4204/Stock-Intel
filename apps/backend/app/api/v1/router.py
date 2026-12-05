from fastapi import APIRouter
from app.api.v1.market import router as market_router
from app.api.v1.screener import router as screener_router
from app.api.v1.recommendations import router as recommendations_router
from app.api.v1.paper import router as paper_router
from app.api.v1.backtests import router as backtests_router
from app.api.v1.fundamentals import router as fundamentals_router
from app.api.v1.ml import router as ml_router
from app.api.v1.research import router as research_router
from app.api.v1.instruments import router as instruments_router
from app.api.v1.websocket import router as ws_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(market_router)
api_router.include_router(screener_router)
api_router.include_router(recommendations_router)
api_router.include_router(paper_router)
api_router.include_router(backtests_router)
api_router.include_router(fundamentals_router)
api_router.include_router(ml_router)
api_router.include_router(research_router)
api_router.include_router(instruments_router)
api_router.include_router(ws_router)
