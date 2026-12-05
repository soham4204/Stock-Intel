import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.modules.paper_trading.broker import ExecutionBroker, OrderRequest, OrderResponse
from app.modules.paper_trading.models import Portfolio, PaperOrder, Position
from app.modules.instruments.models import Instrument
from app.core.logging import logger

class PaperBrokerService(ExecutionBroker):
    """Production-grade paper trading simulation engine with strict cash reconciliation."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_or_create_default_portfolio(self) -> Portfolio:
        stmt = select(Portfolio).limit(1)
        res = await self.session.execute(stmt)
        portfolio = res.scalars().first()
        if not portfolio:
            portfolio = Portfolio(
                id=str(uuid.uuid4()),
                name="Primary Paper Portfolio",
                initial_cash=100000.0,
                current_cash=100000.0,
                created_at=datetime.utcnow()
            )
            self.session.add(portfolio)
            await self.session.commit()
            await self.session.refresh(portfolio)
        return portfolio

    async def submit_order(self, order_req: OrderRequest) -> OrderResponse:
        order_id = str(uuid.uuid4())
        created_at = datetime.utcnow()

        # Find or create instrument
        stmt = select(Instrument).where(Instrument.symbol == order_req.symbol.upper())
        res = await self.session.execute(stmt)
        instrument = res.scalars().first()
        if not instrument:
            instrument = Instrument(
                symbol=order_req.symbol.upper(),
                exchange="NSE",
                active=True
            )
            self.session.add(instrument)
            await self.session.flush()

        # Fetch portfolio
        stmt_p = select(Portfolio).where(Portfolio.id == order_req.portfolio_id)
        res_p = await self.session.execute(stmt_p)
        portfolio = res_p.scalars().first()
        if not portfolio:
            return OrderResponse(
                order_id=order_id,
                status="REJECTED",
                symbol=order_req.symbol,
                side=order_req.side,
                quantity=order_req.quantity,
                rejection_reason="PORTFOLIO_NOT_FOUND",
                created_at=created_at
            )

        if order_req.limit_price is not None:
            fill_price = float(order_req.limit_price)
        else:
            try:
                from app.modules.market_data.service import MarketDataService
                quote = await MarketDataService(self.session).get_latest_quote(order_req.symbol)
                fill_price = float(quote.ltp)
            except Exception:
                fill_price = 100.0
        total_cost = fill_price * order_req.quantity

        if order_req.side.upper() == "BUY":
            if float(portfolio.current_cash) < total_cost:
                return OrderResponse(
                    order_id=order_id,
                    status="REJECTED",
                    symbol=order_req.symbol,
                    side=order_req.side,
                    quantity=order_req.quantity,
                    rejection_reason="INSUFFICIENT_FUNDS",
                    created_at=created_at
                )

            # Deduct cash
            portfolio.current_cash = float(portfolio.current_cash) - total_cost

            # Upsert position
            stmt_pos = select(Position).where(
                Position.portfolio_id == portfolio.id,
                Position.instrument_id == instrument.id
            )
            res_pos = await self.session.execute(stmt_pos)
            pos = res_pos.scalars().first()

            if pos:
                new_qty = pos.quantity + order_req.quantity
                new_avg = ((float(pos.average_price) * pos.quantity) + total_cost) / new_qty
                pos.quantity = new_qty
                pos.average_price = round(new_avg, 4)
                pos.stop_loss = order_req.stop_loss
                pos.target_price = order_req.target_price
                pos.style = order_req.style or pos.style or "swing"
            else:
                pos = Position(
                    portfolio_id=portfolio.id,
                    instrument_id=instrument.id,
                    quantity=order_req.quantity,
                    average_price=round(fill_price, 4),
                    stop_loss=order_req.stop_loss,
                    target_price=order_req.target_price,
                    style=order_req.style or "swing",
                )
                self.session.add(pos)

        elif order_req.side.upper() == "SELL":
            stmt_pos = select(Position).where(
                Position.portfolio_id == portfolio.id,
                Position.instrument_id == instrument.id
            )
            res_pos = await self.session.execute(stmt_pos)
            pos = res_pos.scalars().first()

            if not pos or pos.quantity < order_req.quantity:
                return OrderResponse(
                    order_id=order_id,
                    status="REJECTED",
                    symbol=order_req.symbol,
                    side=order_req.side,
                    quantity=order_req.quantity,
                    rejection_reason="INSUFFICIENT_POSITION_QUANTITY",
                    created_at=created_at
                )

            pos.quantity -= order_req.quantity
            portfolio.current_cash = float(portfolio.current_cash) + total_cost
            if pos.quantity == 0:
                await self.session.delete(pos)

        # Record PaperOrder
        paper_order = PaperOrder(
            id=order_id,
            portfolio_id=portfolio.id,
            recommendation_id=order_req.recommendation_id,
            instrument_id=instrument.id,
            side=order_req.side.upper(),
            quantity=order_req.quantity,
            order_type=order_req.order_type,
            limit_price=fill_price,
            stop_loss=order_req.stop_loss,
            target_price=order_req.target_price,
            fill_price=fill_price,
            status="FILLED",
            created_at=created_at,
            filled_at=datetime.utcnow()
        )
        self.session.add(paper_order)
        await self.session.commit()

        return OrderResponse(
            order_id=order_id,
            status="FILLED",
            symbol=order_req.symbol,
            side=order_req.side,
            quantity=order_req.quantity,
            fill_price=fill_price,
            created_at=created_at,
            filled_at=datetime.utcnow()
        )

    async def cancel_order(self, order_id: str) -> bool:
        stmt = select(PaperOrder).where(PaperOrder.id == order_id)
        res = await self.session.execute(stmt)
        order = res.scalars().first()
        if order and order.status == "PENDING":
            order.status = "CANCELLED"
            await self.session.commit()
            return True
        return False

    async def get_order_status(self, order_id: str) -> Optional[OrderResponse]:
        stmt = select(PaperOrder, Instrument).join(Instrument).where(PaperOrder.id == order_id)
        res = await self.session.execute(stmt)
        row = res.first()
        if not row:
            return None
        order, inst = row
        return OrderResponse(
            order_id=order.id,
            status=order.status,
            symbol=inst.symbol,
            side=order.side,
            quantity=order.quantity,
            fill_price=float(order.fill_price) if order.fill_price else None,
            rejection_reason=order.rejection_reason,
            created_at=order.created_at,
            filled_at=order.filled_at
        )

    async def get_positions(self, portfolio_id: str) -> List[Dict[str, Any]]:
        from app.modules.market_data.service import MarketDataService
        stmt = select(Position, Instrument).join(Instrument).where(Position.portfolio_id == portfolio_id)
        res = await self.session.execute(stmt)
        market_svc = MarketDataService(self.session)
        positions = []
        for pos, inst in res.all():
            avg = float(pos.average_price)
            current_price = avg
            price_status = "stale"
            try:
                quote = await market_svc.get_latest_quote(inst.symbol)
                if quote and quote.ltp > 0:
                    current_price = float(quote.ltp)
                    price_status = "delayed"
            except Exception:
                pass
            market_value = round(current_price * pos.quantity, 2)
            cost_value = avg * pos.quantity
            unrealized_pnl = round(market_value - cost_value, 2)
            unrealized_pnl_pct = round((unrealized_pnl / cost_value) * 100, 2) if cost_value > 0 else 0.0
            positions.append({
                "id": pos.id,
                "symbol": inst.symbol,
                "quantity": pos.quantity,
                "average_price": avg,
                "current_price": round(current_price, 2),
                "market_value": market_value,
                "unrealized_pnl": unrealized_pnl,
                "unrealized_pnl_pct": unrealized_pnl_pct,
                "price_status": price_status,
                "stop_loss": float(pos.stop_loss) if pos.stop_loss else None,
                "target_price": float(pos.target_price) if pos.target_price else None,
                "style": getattr(pos, "style", None) or "swing",
            })
        return positions

    async def get_trade_journal(self, portfolio_id: str) -> Dict[str, Any]:
        stmt = (
            select(PaperOrder, Instrument)
            .join(Instrument)
            .where(PaperOrder.portfolio_id == portfolio_id, PaperOrder.status == "FILLED")
            .order_by(PaperOrder.created_at.asc())
        )
        res = await self.session.execute(stmt)
        holdings: Dict[str, Dict[str, float]] = {}
        closed_trades: List[Dict[str, Any]] = []
        fee_rate = 0.0003  # 0.03% estimated Zerodha statutory/brokerage per side

        for order, inst in res.all():
            sym = inst.symbol
            qty = int(order.quantity)
            price = float(order.fill_price or 0.0)
            if order.side.upper() == "BUY":
                h = holdings.setdefault(sym, {"qty": 0, "avg": 0.0})
                total_qty = h["qty"] + qty
                if total_qty > 0:
                    h["avg"] = ((h["qty"] * h["avg"]) + (qty * price)) / total_qty
                    h["qty"] = total_qty
            elif order.side.upper() == "SELL":
                h = holdings.get(sym)
                if not h or h["qty"] <= 0:
                    continue
                matched_qty = min(qty, int(h["qty"]))
                entry_price = h["avg"]
                gross_pnl = (price - entry_price) * matched_qty
                fees = ((entry_price * matched_qty) + (price * matched_qty)) * fee_rate
                net_pnl = round(gross_pnl - fees, 2)
                pnl_pct = round(((price - entry_price) / entry_price) * 100, 2) if entry_price > 0 else 0.0
                closed_trades.append({
                    "symbol": sym,
                    "quantity": matched_qty,
                    "entry_price": round(entry_price, 2),
                    "exit_price": round(price, 2),
                    "net_pnl": net_pnl,
                    "pnl_pct": pnl_pct,
                    "fees": round(fees, 2),
                    "closed_at": (order.filled_at or order.created_at).isoformat(),
                })
                h["qty"] -= matched_qty

        total_closed = len(closed_trades)
        wins = sum(1 for t in closed_trades if t["net_pnl"] > 0)
        realized_pnl = round(sum(t["net_pnl"] for t in closed_trades), 2)
        win_rate_pct = round((wins / total_closed) * 100, 2) if total_closed > 0 else 0.0
        return {
            "total_closed": total_closed,
            "win_rate_pct": win_rate_pct,
            "realized_pnl": realized_pnl,
            "closed_trades": list(reversed(closed_trades)),
        }

    async def get_account_balance(self, portfolio_id: str) -> Dict[str, float]:
        stmt = select(Portfolio).where(Portfolio.id == portfolio_id)
        res = await self.session.execute(stmt)
        portfolio = res.scalars().first()
        if not portfolio:
            return {"initial_cash": 0.0, "current_cash": 0.0}
        return {
            "initial_cash": float(portfolio.initial_cash),
            "current_cash": float(portfolio.current_cash)
        }

    async def square_off_intraday(self, price_by_symbol: Dict[str, float]) -> int:
        """Flatten positions opened as intraday, using the latest cached price."""
        portfolio = await self.get_or_create_default_portfolio()
        positions = await self.get_positions(portfolio.id)
        closed = 0
        for pos in positions:
            if pos.get("style") != "intraday" or pos["quantity"] <= 0:
                continue
            price = price_by_symbol.get(pos["symbol"])
            if not price:
                continue
            await self.submit_order(OrderRequest(
                portfolio_id=portfolio.id,
                symbol=pos["symbol"],
                side="SELL",
                quantity=pos["quantity"],
                limit_price=price,
                style="intraday",
            ))
            closed += 1
        return closed

