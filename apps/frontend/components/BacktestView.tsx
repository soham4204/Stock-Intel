"use client";

import React, { useState, useEffect, useRef } from "react";
import { createChart, ColorType, AreaSeries, Time } from "lightweight-charts";
import { api, BacktestMetrics } from "@/lib/api";
import { Play, TrendingUp, AlertTriangle, CheckCircle2, Shield, Calendar, ArrowUpRight, ArrowDownRight } from "lucide-react";

export default function BacktestView() {
  const [symbol, setSymbol] = useState("ICICIBANK");
  const [period, setPeriod] = useState("2y");
  const [metrics, setMetrics] = useState<BacktestMetrics | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const equityChartRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!equityChartRef.current || !metrics?.equity_curve || metrics.equity_curve.length === 0) return;
    const chart = createChart(equityChartRef.current, {
      layout: { background: { type: ColorType.Solid, color: "#090d1a" }, textColor: "#64748b", fontSize: 11 },
      grid: { vertLines: { color: "#131a2c" }, horzLines: { color: "#131a2c" } },
      rightPriceScale: { borderColor: "#1e293b" },
      timeScale: { borderColor: "#1e293b", fixLeftEdge: true },
      width: equityChartRef.current.clientWidth,
      height: 220,
    });
    const series = chart.addSeries(AreaSeries, {
      lineColor: "#10b981",
      topColor: "rgba(16, 185, 129, 0.35)",
      bottomColor: "rgba(16, 185, 129, 0.02)",
      lineWidth: 2,
    });
    series.setData(
      metrics.equity_curve.map((pt) => ({
        time: new Date(pt.date).toISOString().split("T")[0] as unknown as Time,
        value: pt.equity,
      }))
    );
    chart.timeScale().fitContent();
    const onResize = () => {
      if (equityChartRef.current) chart.applyOptions({ width: equityChartRef.current.clientWidth });
    };
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      chart.remove();
    };
  }, [metrics]);

  const handleRunBacktest = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setErrorMsg(null);
    try {
      const data = await api.runBacktest(symbol.toUpperCase(), period);
      setMetrics(data);
    } catch (err: unknown) {
      console.error(err);
      setErrorMsg(`Backtest failed: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {errorMsg && (
        <div className="p-4 bg-rose-950/60 border border-rose-800 rounded-xl text-rose-200 text-xs flex items-center justify-between">
          <span>{errorMsg}</span>
          <button
            onClick={handleRunBacktest}
            className="px-3 py-1 bg-rose-900 hover:bg-rose-800 text-white rounded font-medium text-xs transition"
          >
            Retry
          </button>
        </div>
      )}

      {/* Control Banner */}
      <div className="bg-[#0b0f19] border border-slate-800/80 p-6 rounded-2xl shadow-xl flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2">
            <h2 className="text-xl font-black text-slate-100 tracking-tight">Institutional Strategy Backtester</h2>
            <span className="text-[10px] bg-emerald-950 text-emerald-400 border border-emerald-800/80 px-2 py-0.5 rounded font-mono font-bold">
              REALISTIC SIMULATION
            </span>
          </div>
          <p className="text-xs text-slate-400 mt-1 max-w-2xl leading-relaxed">
            Models fills at the next trading session&apos;s Open with 0.10% slippage, 0.03% exchange statutory fees, and strict 2.0x ATR stop-loss checks.
          </p>
        </div>

        <form onSubmit={handleRunBacktest} className="flex items-center space-x-2.5 w-full md:w-auto">
          <input
            type="text"
            value={symbol}
            onChange={(e) => setSymbol(e.target.value.toUpperCase())}
            placeholder="NSE Symbol"
            className="w-32 bg-[#05070d] border border-slate-800 rounded-xl px-3.5 py-2.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-emerald-500/80 font-mono font-bold uppercase"
          />

          <select
            value={period}
            onChange={(e) => setPeriod(e.target.value)}
            className="bg-[#05070d] border border-slate-800 rounded-xl px-3 py-2.5 text-xs text-slate-200 focus:outline-none focus:border-emerald-500/80 font-bold"
          >
            <option value="1y">1 Year</option>
            <option value="2y">2 Years</option>
            <option value="5y">5 Years</option>
          </select>

          <button
            type="submit"
            disabled={loading}
            className="flex items-center space-x-2 bg-gradient-to-r from-emerald-600 to-teal-500 hover:from-emerald-500 hover:to-teal-400 text-slate-950 px-5 py-2.5 rounded-xl text-xs font-black transition duration-150 shadow-lg shadow-emerald-500/20 disabled:opacity-50"
          >
            <Play className="h-4 w-4 fill-current" />
            <span>{loading ? "Simulating..." : "Run Test"}</span>
          </button>
        </form>
      </div>

      {metrics && (
        <div className="space-y-6">
          {/* Key Metrics Cards */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3.5">
            <div className="bg-[#0b0f19] border border-slate-800/80 p-4 rounded-xl shadow-lg">
              <div className="text-[10px] text-slate-400 font-bold uppercase tracking-wider">Net Return</div>
              <div className={`text-xl font-black font-mono mt-1 ${metrics.net_return_pct >= 0 ? "text-emerald-400" : "text-rose-400"}`}>
                {metrics.net_return_pct >= 0 ? "+" : ""}{metrics.net_return_pct}%
              </div>
              <div className="text-[10px] text-slate-500 mt-0.5">After costs & slippage</div>
            </div>

            <div className="bg-[#0b0f19] border border-slate-800/80 p-4 rounded-xl shadow-lg">
              <div className="text-[10px] text-slate-400 font-bold uppercase tracking-wider">Win Rate</div>
              <div className="text-xl font-black font-mono text-slate-100 mt-1">{metrics.win_rate_pct}%</div>
              <div className="text-[10px] text-slate-500 mt-0.5">
                {metrics.winning_trades}W / {metrics.losing_trades}L trades
              </div>
            </div>

            <div className="bg-[#0b0f19] border border-slate-800/80 p-4 rounded-xl shadow-lg">
              <div className="text-[10px] text-slate-400 font-bold uppercase tracking-wider">Profit Factor</div>
              <div className="text-xl font-black font-mono text-emerald-400 mt-1">{metrics.profit_factor}</div>
              <div className="text-[10px] text-slate-500 mt-0.5">Gross gains / losses</div>
            </div>

            <div className="bg-[#0b0f19] border border-slate-800/80 p-4 rounded-xl shadow-lg">
              <div className="text-[10px] text-slate-400 font-bold uppercase tracking-wider">Max Drawdown</div>
              <div className="text-xl font-black font-mono text-rose-400 mt-1">-{metrics.max_drawdown_pct}%</div>
              <div className="text-[10px] text-slate-500 mt-0.5">Peak-to-trough decline</div>
            </div>

            <div className="bg-[#0b0f19] border border-slate-800/80 p-4 rounded-xl shadow-lg">
              <div className="text-[10px] text-slate-400 font-bold uppercase tracking-wider">Sharpe Ratio</div>
              <div className="text-xl font-black font-mono text-sky-400 mt-1">{metrics.sharpe_ratio}</div>
              <div className="text-[10px] text-slate-500 mt-0.5">Risk-adjusted return</div>
            </div>

            <div className="bg-[#0b0f19] border border-slate-800/80 p-4 rounded-xl shadow-lg">
              <div className="text-[10px] text-slate-400 font-bold uppercase tracking-wider">Avg Holding</div>
              <div className="text-xl font-black font-mono text-slate-200 mt-1">{metrics.avg_holding_days} d</div>
              <div className="text-[10px] text-slate-500 mt-0.5">Average swing length</div>
            </div>
          </div>

          {/* Equity Curve Chart */}
          {metrics.equity_curve && metrics.equity_curve.length > 0 && (
            <div className="bg-[#0b0f19] border border-slate-800/80 rounded-2xl p-4 shadow-xl">
              <div className="flex items-center justify-between mb-2">
                <h3 className="font-bold text-slate-100 text-sm tracking-tight">Simulated Equity Curve</h3>
                <span className="text-[11px] font-mono text-slate-400">
                  INR {metrics.initial_capital.toLocaleString()} → INR {metrics.final_equity.toLocaleString()}
                </span>
              </div>
              <div ref={equityChartRef} className="w-full rounded-xl overflow-hidden" />
            </div>
          )}

          {/* Trade Journal Table */}
          <div className="bg-[#0b0f19] border border-slate-800/80 rounded-2xl overflow-hidden shadow-2xl">
            <div className="p-4 border-b border-slate-800/80 flex items-center justify-between">
              <h3 className="font-bold text-slate-100 text-sm tracking-tight">
                Simulated Execution Audit ({metrics.total_trades} recorded fills)
              </h3>
              <span className="text-[11px] text-slate-500 font-mono">Timestamped Trade Journal</span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-slate-300">
                <thead className="bg-[#05070d] text-[11px] uppercase tracking-wider text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="px-5 py-3.5">Entry Date</th>
                    <th className="px-5 py-3.5">Exit Date</th>
                    <th className="px-5 py-3.5">Entry Price</th>
                    <th className="px-5 py-3.5">Exit Price</th>
                    <th className="px-5 py-3.5">Shares</th>
                    <th className="px-5 py-3.5">Realized P&L</th>
                    <th className="px-5 py-3.5">Return %</th>
                    <th className="px-5 py-3.5">Trigger</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-mono text-xs">
                  {metrics.trades.map((t, idx) => (
                    <tr key={idx} className="hover:bg-slate-800/30 transition">
                      <td className="px-5 py-3.5 text-slate-400">{new Date(t.entry_date).toISOString().split("T")[0]}</td>
                      <td className="px-5 py-3.5 text-slate-400">{new Date(t.exit_date).toISOString().split("T")[0]}</td>
                      <td className="px-5 py-3.5 text-slate-200">INR {t.entry_price}</td>
                      <td className="px-5 py-3.5 text-slate-200">INR {t.exit_price}</td>
                      <td className="px-5 py-3.5 font-bold text-slate-100">{t.shares}</td>
                      <td className={`px-5 py-3.5 font-bold ${t.pnl >= 0 ? "text-emerald-400" : "text-rose-400"}`}>
                        {t.pnl >= 0 ? "+" : ""}INR {t.pnl.toLocaleString()}
                      </td>
                      <td className={`px-5 py-3.5 font-bold ${t.pnl_pct >= 0 ? "text-emerald-400" : "text-rose-400"}`}>
                        {t.pnl_pct >= 0 ? "+" : ""}{t.pnl_pct}%
                      </td>
                      <td className="px-5 py-3.5 font-sans">
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-black uppercase tracking-wider ${
                            t.exit_reason === "TARGET_HIT"
                              ? "bg-emerald-950 text-emerald-400 border border-emerald-700"
                              : t.exit_reason === "STOP_LOSS"
                              ? "bg-rose-950 text-rose-400 border border-rose-700"
                              : "bg-slate-800 text-slate-300"
                          }`}
                        >
                          {t.exit_reason}
                        </span>
                      </td>
                    </tr>
                  ))}
                  {metrics.trades.length === 0 && (
                    <tr>
                      <td colSpan={8} className="px-5 py-10 text-center text-slate-500 font-sans">
                        No trade triggers were confirmed for {symbol} within the backtest window.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
