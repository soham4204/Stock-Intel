import numpy as np
from datetime import datetime
from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from app.integrations.brokers.base import CandleData
from app.modules.technical.calculations import (
    calculate_ema,
    calculate_rsi,
    calculate_macd,
    calculate_atr,
    calculate_adx,
    calculate_sma
)

class TradeRecord(BaseModel):
    entry_date: datetime
    exit_date: datetime
    entry_price: float
    exit_price: float
    shares: int
    pnl: float
    pnl_pct: float
    exit_reason: str # "TARGET_HIT", "STOP_LOSS", "TIME_EXIT"
    holding_days: int

class EquityPoint(BaseModel):
    date: datetime
    equity: float

class BacktestMetrics(BaseModel):
    symbol: str
    start_date: datetime
    end_date: datetime
    initial_capital: float
    final_equity: float
    net_return_pct: float
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate_pct: float
    profit_factor: float
    max_drawdown_pct: float
    sharpe_ratio: float
    avg_holding_days: float
    trades: List[TradeRecord]
    equity_curve: List[EquityPoint] = []

class BacktestEngine:
    """Institutional-grade backtesting simulator with execution lag, slippage, and fees."""

    def __init__(
        self,
        initial_capital: float = 100000.0,
        risk_per_trade_pct: float = 0.005, # 0.5%
        slippage_pct: float = 0.001,       # 0.1% per trade
        brokerage_pct: float = 0.0003,     # 0.03% (NSE equity delivery/swing)
        max_holding_days: int = 20,
        min_risk_reward: float = 2.0
    ):
        self.initial_capital = initial_capital
        self.risk_per_trade_pct = risk_per_trade_pct
        self.slippage_pct = slippage_pct
        self.brokerage_pct = brokerage_pct
        self.max_holding_days = max_holding_days
        self.min_risk_reward = min_risk_reward

    def run(self, symbol: str, candles: List[CandleData]) -> BacktestMetrics:
        if len(candles) < 60:
            raise ValueError(f"Insufficient candles ({len(candles)}) for backtesting {symbol}")

        # Ensure chronological order
        candles_sorted = sorted(candles, key=lambda c: c.timestamp)
        n = len(candles_sorted)

        dates = [c.timestamp for c in candles_sorted]
        opens = np.array([c.open for c in candles_sorted], dtype=np.float64)
        highs = np.array([c.high for c in candles_sorted], dtype=np.float64)
        lows = np.array([c.low for c in candles_sorted], dtype=np.float64)
        closes = np.array([c.close for c in candles_sorted], dtype=np.float64)
        volumes = np.array([c.volume for c in candles_sorted], dtype=np.float64)

        # Precompute indicators across whole series
        ema_20 = calculate_ema(closes, 20)
        ema_50 = calculate_ema(closes, 50)
        ema_200 = calculate_ema(closes, 200) if n >= 200 else np.full_like(closes, np.nan)
        rsi_14 = calculate_rsi(closes, 14)
        macd_dict = calculate_macd(closes, 12, 26, 9)
        macd = macd_dict["macd"]
        macd_sig = macd_dict["signal"]
        adx_14 = calculate_adx(highs, lows, closes, 14)
        atr_14 = calculate_atr(highs, lows, closes, 14)
        vol_sma_20 = calculate_sma(volumes, 20)

        capital = self.initial_capital
        peak_capital = capital
        max_drawdown = 0.0
        trades: List[TradeRecord] = []
        equity_curve: List[float] = [capital]

        in_position = False
        entry_idx = 0
        entry_price = 0.0
        shares = 0
        stop_loss = 0.0
        target_price = 0.0

        # Start evaluation after warmup period
        warmup = 50
        for i in range(warmup, n - 1):
            curr_equity = capital
            if in_position:
                curr_equity += shares * (closes[i] - entry_price)

            peak_capital = max(peak_capital, curr_equity)
            dd = (peak_capital - curr_equity) / peak_capital if peak_capital > 0 else 0.0
            max_drawdown = max(max_drawdown, dd)
            equity_curve.append(curr_equity)

            # Check position exit if in position
            if in_position:
                bars_held = i - entry_idx
                h = highs[i]
                l = lows[i]

                exit_price = None
                exit_reason = None

                # Check Stop Loss first (conservative)
                if l <= stop_loss:
                    exit_price = min(opens[i], stop_loss) * (1.0 - self.slippage_pct)
                    exit_reason = "STOP_LOSS"
                elif h >= target_price:
                    exit_price = target_price * (1.0 - self.slippage_pct)
                    exit_reason = "TARGET_HIT"
                elif bars_held >= self.max_holding_days:
                    exit_price = closes[i] * (1.0 - self.slippage_pct)
                    exit_reason = "TIME_EXIT"

                if exit_price is not None:
                    # Apply brokerage fee on exit
                    exit_net = exit_price * (1.0 - self.brokerage_pct)
                    proceeds = shares * exit_net
                    pnl = proceeds - (shares * entry_price)
                    pnl_pct = round(((exit_price - entry_price) / entry_price) * 100.0, 2)
                    capital += proceeds

                    trades.append(TradeRecord(
                        entry_date=dates[entry_idx],
                        exit_date=dates[i],
                        entry_price=round(entry_price, 2),
                        exit_price=round(exit_price, 2),
                        shares=shares,
                        pnl=round(pnl, 2),
                        pnl_pct=pnl_pct,
                        exit_reason=exit_reason,
                        holding_days=bars_held
                    ))

                    in_position = False
                    shares = 0
                    continue

            # Check entry signal on bar i close
            if not in_position:
                # MTM-01 conditions on bar i
                c = closes[i]
                e50 = ema_50[i]
                r = rsi_14[i]
                m = macd[i]
                ms = macd_sig[i]
                adx = adx_14[i]
                atr = atr_14[i]
                v_avg = vol_sma_20[i]
                v_ratio = (volumes[i] / v_avg) if (v_avg and v_avg > 0) else 1.0

                if (
                    not np.isnan(e50) and c > e50 and
                    not np.isnan(r) and 50.0 <= r <= 70.0 and
                    not np.isnan(m) and not np.isnan(ms) and m > ms and
                    not np.isnan(adx) and adx >= 20.0 and
                    v_ratio >= 1.0 and
                    not np.isnan(atr) and atr > 0
                ):
                    # Signal generated after close of bar i.
                    # Realistic execution: Fill on next bar (i + 1) open + slippage!
                    next_open = opens[i + 1]
                    sim_entry = next_open * (1.0 + self.slippage_pct)

                    risk_dist = round(2.0 * atr, 2)
                    sim_sl = round(sim_entry - risk_dist, 2)
                    sim_tp = round(sim_entry + (2.0 * risk_dist), 2)

                    if sim_sl > 0 and sim_sl < sim_entry:
                        risk_per_share = sim_entry - sim_sl
                        risk_budget = capital * self.risk_per_trade_pct
                        calc_shares = int(risk_budget // risk_per_share)

                        if calc_shares > 0 and (calc_shares * sim_entry) <= capital:
                            # Execute fill with fees
                            cost = calc_shares * sim_entry * (1.0 + self.brokerage_pct)
                            capital -= cost
                            in_position = True
                            entry_idx = i + 1
                            entry_price = sim_entry
                            shares = calc_shares
                            stop_loss = sim_sl
                            target_price = sim_tp

        # Close any lingering open position at last close
        if in_position:
            last_exit = closes[-1] * (1.0 - self.slippage_pct)
            proceeds = shares * last_exit * (1.0 - self.brokerage_pct)
            pnl = proceeds - (shares * entry_price)
            pnl_pct = round(((last_exit - entry_price) / entry_price) * 100.0, 2)
            capital += proceeds
            trades.append(TradeRecord(
                entry_date=dates[entry_idx],
                exit_date=dates[-1],
                entry_price=round(entry_price, 2),
                exit_price=round(last_exit, 2),
                shares=shares,
                pnl=round(pnl, 2),
                pnl_pct=pnl_pct,
                exit_reason="TIME_EXIT",
                holding_days=n - 1 - entry_idx
            ))

        # Performance calculations
        net_return_pct = round(((capital - self.initial_capital) / self.initial_capital) * 100.0, 2)
        total_trades = len(trades)
        winning_trades = sum(1 for t in trades if t.pnl > 0)
        losing_trades = sum(1 for t in trades if t.pnl <= 0)
        win_rate = round((winning_trades / total_trades) * 100.0, 2) if total_trades > 0 else 0.0

        gross_profit = sum(t.pnl for t in trades if t.pnl > 0)
        gross_loss = abs(sum(t.pnl for t in trades if t.pnl < 0))
        profit_factor = round(gross_profit / gross_loss, 2) if gross_loss > 0 else (99.0 if gross_profit > 0 else 0.0)

        avg_holding = round(sum(t.holding_days for t in trades) / total_trades, 1) if total_trades > 0 else 0.0

        # Approximate annualized Sharpe (daily returns)
        eq_arr = np.array(equity_curve)
        daily_returns = np.diff(eq_arr) / eq_arr[:-1]
        mean_ret = np.mean(daily_returns) if len(daily_returns) > 0 else 0.0
        std_ret = np.std(daily_returns) if len(daily_returns) > 0 else 1.0
        sharpe = round((mean_ret / std_ret) * np.sqrt(252), 2) if std_ret > 0 else 0.0

        warmup = 50 if n < 200 else 200
        curve_dates = dates[warmup:]
        curve_points = [
            EquityPoint(date=d, equity=round(float(eq), 2))
            for d, eq in zip(curve_dates, equity_curve[1:])
        ]

        return BacktestMetrics(
            symbol=symbol,
            start_date=dates[warmup],
            end_date=dates[-1],
            initial_capital=self.initial_capital,
            final_equity=round(capital, 2),
            net_return_pct=net_return_pct,
            total_trades=total_trades,
            winning_trades=winning_trades,
            losing_trades=losing_trades,
            win_rate_pct=win_rate,
            profit_factor=profit_factor,
            max_drawdown_pct=round(max_drawdown * 100.0, 2),
            sharpe_ratio=sharpe,
            avg_holding_days=avg_holding,
            trades=trades,
            equity_curve=curve_points,
        )

