from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel

class OrderRequest(BaseModel):
    portfolio_id: str
    symbol: str
    side: str # BUY, SELL
    quantity: int
    order_type: str = "LIMIT" # MARKET, LIMIT
    limit_price: Optional[float] = None
    stop_loss: Optional[float] = None
    target_price: Optional[float] = None
    recommendation_id: Optional[str] = None
    style: str = "swing"

class OrderResponse(BaseModel):
    order_id: str
    status: str # CREATED, PENDING, FILLED, REJECTED, CANCELLED
    symbol: str
    side: str
    quantity: int
    fill_price: Optional[float] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    filled_at: Optional[datetime] = None

class ExecutionBroker(ABC):
    """Abstract broker interface guaranteeing modularity before live broker swap."""

    @abstractmethod
    async def submit_order(self, order: OrderRequest) -> OrderResponse:
        pass

    @abstractmethod
    async def cancel_order(self, order_id: str) -> bool:
        pass

    @abstractmethod
    async def get_order_status(self, order_id: str) -> Optional[OrderResponse]:
        pass

    @abstractmethod
    async def get_positions(self, portfolio_id: str) -> List[Dict[str, Any]]:
        pass

    @abstractmethod
    async def get_account_balance(self, portfolio_id: str) -> Dict[str, float]:
        pass

