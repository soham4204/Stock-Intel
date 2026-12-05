import math
from typing import Optional, Dict, Any, List
from pydantic import BaseModel

class StatutoryChargesBreakdown(BaseModel):
    brokerage: float # ₹0 for Zerodha CNC Delivery
    stt: float       # 0.1% on buy and sell
    exchange_charges: float # 0.00307%
    stamp_duty: float # 0.015% (buy only)
    sebi_charges: float # ₹10 per crore
    gst: float       # 18% on (brokerage + exchange + sebi)
    dp_charges: float # ₹15.34 flat on sell
    total_charges: float
    net_pnl_at_target_1: float
    net_pnl_at_target_2: float
    net_pnl_at_stop_loss: float

class GTTOCOOrderPlan(BaseModel):
    name: str
    quantity: int
    trigger_price_sl: float
    limit_price_sl: float
    trigger_price_target: float
    limit_price_target: float

class PositionSizeResult(BaseModel):
    allowed: bool
    portfolio_equity: float
    max_risk_budget: float # e.g. ₹500 at 0.5%
    risk_fraction_pct: float # e.g. 0.5%
    entry_reference: float
    stop_loss: float
    target_1: float
    target_2: Optional[float] = None
    risk_per_share: float # entry - stop_loss
    quantity: int
    capital_required: float # quantity * entry
    risk_amount: float # quantity * risk_per_share
    reward_to_risk_ratio: float
    rejection_reason: Optional[str] = None
    statutory_charges: Optional[StatutoryChargesBreakdown] = None
    gtt_oco_plans: Optional[List[GTTOCOOrderPlan]] = None

class RiskEngine:
    """Institutional Risk Management, Position Sizing, and Indian Statutory Cost Engine."""

    @classmethod
    def calculate_statutory_charges(
        cls,
        quantity: int,
        entry_price: float,
        stop_loss: float,
        target_1: float,
        target_2: Optional[float] = None
    ) -> StatutoryChargesBreakdown:
        if quantity <= 0:
            return StatutoryChargesBreakdown(
                brokerage=0.0, stt=0.0, exchange_charges=0.0,
                stamp_duty=0.0, sebi_charges=0.0, gst=0.0, dp_charges=0.0,
                total_charges=0.0, net_pnl_at_target_1=0.0,
                net_pnl_at_target_2=0.0, net_pnl_at_stop_loss=0.0
            )

        buy_turnover = quantity * entry_price
        target_2_price = target_2 if target_2 else target_1

        # Charges on BUY (CNC Delivery)
        buy_stt = round(buy_turnover * 0.0010, 2)
        buy_exchange = round(buy_turnover * 0.0000307, 2)
        buy_stamp = round(buy_turnover * 0.00015, 2)
        buy_sebi = round(buy_turnover * 0.000001, 2)
        buy_gst = round((buy_exchange + buy_sebi) * 0.18, 2)

        def _calc_exit(exit_price: float) -> tuple[float, float]:
            sell_turnover = quantity * exit_price
            sell_stt = round(sell_turnover * 0.0010, 2)
            sell_exchange = round(sell_turnover * 0.0000307, 2)
            sell_sebi = round(sell_turnover * 0.000001, 2)
            sell_gst = round((sell_exchange + sell_sebi) * 0.18, 2)
            dp_charge = 15.34 # Flat Zerodha CDSL DP charge per scrip per exit

            total = round(
                buy_stt + buy_exchange + buy_stamp + buy_sebi + buy_gst +
                sell_stt + sell_exchange + sell_sebi + sell_gst + dp_charge,
                2
            )
            gross_pnl = sell_turnover - buy_turnover
            net_pnl = round(gross_pnl - total, 2)
            return total, net_pnl

        tot_sl, net_sl = _calc_exit(stop_loss)
        tot_tp1, net_tp1 = _calc_exit(target_1)
        tot_tp2, net_tp2 = _calc_exit(target_2_price)

        return StatutoryChargesBreakdown(
            brokerage=0.0,
            stt=round(buy_stt * 2, 2), # approx combined roundtrip
            exchange_charges=round(buy_exchange * 2, 2),
            stamp_duty=buy_stamp,
            sebi_charges=round(buy_sebi * 2, 2),
            gst=round(buy_gst * 2, 2),
            dp_charges=15.34,
            total_charges=tot_tp1,
            net_pnl_at_target_1=net_tp1,
            net_pnl_at_target_2=net_tp2,
            net_pnl_at_stop_loss=net_sl
        )

    @classmethod
    def calculate_position(
        cls,
        equity: float,
        entry_price: float,
        stop_loss: float,
        target_price: float,
        target_2: Optional[float] = None,
        risk_fraction: float = 0.005, # 0.5%
        min_risk_reward: float = 2.0,
        available_cash: Optional[float] = None
    ) -> PositionSizeResult:
        if available_cash is None:
            available_cash = equity

        if any(math.isnan(x) for x in (equity, entry_price, stop_loss, target_price)):
            return PositionSizeResult(
                allowed=False,
                portfolio_equity=equity,
                max_risk_budget=0.0,
                risk_fraction_pct=risk_fraction * 100.0,
                entry_reference=entry_price,
                stop_loss=stop_loss,
                target_1=target_price,
                target_2=target_2,
                risk_per_share=0.0,
                quantity=0,
                capital_required=0.0,
                risk_amount=0.0,
                reward_to_risk_ratio=0.0,
                rejection_reason="INVALID_PRICE_NAN"
            )

        # Check 1: Stop-loss validation
        if stop_loss >= entry_price or stop_loss <= 0:
            return PositionSizeResult(
                allowed=False,
                portfolio_equity=equity,
                max_risk_budget=round(equity * risk_fraction, 2),
                risk_fraction_pct=risk_fraction * 100.0,
                entry_reference=entry_price,
                stop_loss=stop_loss,
                target_1=target_price,
                target_2=target_2,
                risk_per_share=0.0,
                quantity=0,
                capital_required=0.0,
                risk_amount=0.0,
                reward_to_risk_ratio=0.0,
                rejection_reason="INVALID_STOP_LOSS"
            )

        # Check 2: Minimum Risk / Reward
        risk_per_share = round(entry_price - stop_loss, 2)
        reward_per_share = round(target_price - entry_price, 2)
        rr_ratio = round(reward_per_share / risk_per_share, 2) if risk_per_share > 0 else 0.0

        if reward_per_share <= 0 or rr_ratio < (min_risk_reward - 0.05):
            return PositionSizeResult(
                allowed=False,
                portfolio_equity=equity,
                max_risk_budget=round(equity * risk_fraction, 2),
                risk_fraction_pct=risk_fraction * 100.0,
                entry_reference=entry_price,
                stop_loss=stop_loss,
                target_1=target_price,
                target_2=target_2,
                risk_per_share=risk_per_share,
                quantity=0,
                capital_required=0.0,
                risk_amount=0.0,
                reward_to_risk_ratio=rr_ratio,
                rejection_reason="POOR_RISK_REWARD"
            )

        # Formula: Exact Risk Budget = Equity * RiskFraction
        # Quantity = floor(TotalRiskBudget / RiskPerShare)
        total_risk_budget = round(equity * risk_fraction, 2)
        raw_quantity = int(total_risk_budget // risk_per_share)

        if raw_quantity <= 0:
            return PositionSizeResult(
                allowed=False,
                portfolio_equity=equity,
                max_risk_budget=total_risk_budget,
                risk_fraction_pct=risk_fraction * 100.0,
                entry_reference=entry_price,
                stop_loss=stop_loss,
                target_1=target_price,
                target_2=target_2,
                risk_per_share=risk_per_share,
                quantity=0,
                capital_required=0.0,
                risk_amount=0.0,
                reward_to_risk_ratio=rr_ratio,
                rejection_reason="POSITION_SIZE_TOO_SMALL"
            )

        # Capital constraints
        capital_required = round(raw_quantity * entry_price, 2)
        if capital_required > available_cash:
            affordable_qty = int(available_cash // entry_price)
            if affordable_qty <= 0:
                return PositionSizeResult(
                    allowed=False,
                    portfolio_equity=equity,
                    max_risk_budget=total_risk_budget,
                    risk_fraction_pct=risk_fraction * 100.0,
                    entry_reference=entry_price,
                    stop_loss=stop_loss,
                    target_1=target_price,
                    target_2=target_2,
                    risk_per_share=risk_per_share,
                    quantity=0,
                    capital_required=capital_required,
                    risk_amount=round(raw_quantity * risk_per_share, 2),
                    reward_to_risk_ratio=rr_ratio,
                    rejection_reason="INSUFFICIENT_CASH"
                )
            raw_quantity = affordable_qty
            capital_required = round(raw_quantity * entry_price, 2)

        actual_risk = round(raw_quantity * risk_per_share, 2)

        # Statutory taxes & DP charges
        charges = cls.calculate_statutory_charges(
            quantity=raw_quantity,
            entry_price=entry_price,
            stop_loss=stop_loss,
            target_1=target_price,
            target_2=target_2
        )

        # Pre-computed Zerodha GTT OCO Split Orders
        gtt_plans = []
        if raw_quantity >= 2 and target_2:
            qty_part1 = raw_quantity // 2
            qty_part2 = raw_quantity - qty_part1
            gtt_plans = [
                GTTOCOOrderPlan(
                    name="OCO Leg 1 (Target 1 Exit)",
                    quantity=qty_part1,
                    trigger_price_sl=stop_loss,
                    limit_price_sl=round(stop_loss * 0.998, 2),
                    trigger_price_target=target_price,
                    limit_price_target=target_price
                ),
                GTTOCOOrderPlan(
                    name="OCO Leg 2 (Target 2 Runner Exit)",
                    quantity=qty_part2,
                    trigger_price_sl=stop_loss,
                    limit_price_sl=round(stop_loss * 0.998, 2),
                    trigger_price_target=target_2,
                    limit_price_target=target_2
                )
            ]
        else:
            gtt_plans = [
                GTTOCOOrderPlan(
                    name="OCO Primary",
                    quantity=raw_quantity,
                    trigger_price_sl=stop_loss,
                    limit_price_sl=round(stop_loss * 0.998, 2),
                    trigger_price_target=target_price,
                    limit_price_target=target_price
                )
            ]

        return PositionSizeResult(
            allowed=True,
            portfolio_equity=equity,
            max_risk_budget=total_risk_budget,
            risk_fraction_pct=round(risk_fraction * 100.0, 2),
            entry_reference=entry_price,
            stop_loss=stop_loss,
            target_1=target_price,
            target_2=target_2,
            risk_per_share=risk_per_share,
            quantity=raw_quantity,
            capital_required=capital_required,
            risk_amount=actual_risk,
            reward_to_risk_ratio=rr_ratio,
            rejection_reason=None,
            statutory_charges=charges,
            gtt_oco_plans=gtt_plans
        )
