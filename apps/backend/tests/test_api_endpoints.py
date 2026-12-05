import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.core.database import init_db

@pytest.mark.asyncio
async def test_api_health():
    await init_db()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"
        assert data["market"] == "NSE/BSE"

@pytest.mark.asyncio
async def test_paper_portfolio():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/api/v1/paper/portfolio")
        assert resp.status_code == 200
        data = resp.json()
        assert "portfolio_id" in data
        assert "balances" in data
        assert data["balances"]["current_cash"] >= 0

