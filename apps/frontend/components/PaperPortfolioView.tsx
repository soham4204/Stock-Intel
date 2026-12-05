"use client";

import React, { useState, useEffect } from "react";
import { api, PortfolioResponse, PaperJournalResponse } from "@/lib/api";
import { Wallet, TrendingUp, RefreshCw, AlertCircle, ArrowDownRight, ArrowUpRight } from "lucide-react";

export default function PaperPortfolioView() {
  const [portfolio, setPortfolio] = useState<PortfolioResponse | null>(null);
  const [journal, setJournal] = useState<PaperJournalResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const fetchPortfolio = async () => {
    setLoading(true);
    setActionMsg(null);
    setErrorMsg(null);
    try {
      const [data, journalData] = await Promise.all([
        api.getPortfolio(),
        api.getPaperJournal().catch(() => null),
      ]);
      setPortfolio(data);
      setJournal(journalData);
    } catch (err: unknown) {
      console.error(err);
      setErrorMsg(`Failed to load portfolio (${err instanceof Error ? err.message : String(err)}). Ensure backend is active.`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void (async () => {
      try {
        const [data, journalData] = await Promise.all([
          api.getPortfolio(),
          api.getPaperJournal().catch(() => null),
        ]);
        setPortfolio(data);
        setJournal(journalData);
      } catch (err: unknown) {
        console.error(err);
        setErrorMsg(`Failed to load portfolio (${err instanceof Error ? err.message : String(err)}). Ensure backend is active.`);
      }
    })();
  }, []);

  const handleSellPosition = async (pos: PortfolioResponse["positions"][number]) => {
    if (!portfolio) return;
    try {
      const res = await api.submitPaperOrder({
        portfolio_id: portfolio.portfolio_id,
        symbol: pos.symbol,
        side: "SELL",
        quantity: pos.quantity,
      });
      setActionMsg(`Square-off completed: Sold ${res.quantity} shares of ${res.symbol} at INR ${res.fill_price}`);
      fetchPortfolio();
    } catch (err: unknown) {
      alert(`Sell order failed: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  const initialCash = portfolio?.balances?.initial_cash || 100000;
  const currentCash = portfolio?.balances?.current_cash || 100000;
  const investedValue = (portfolio?.positions || []).reduce(
    (acc, pos) => acc + (pos.market_value ?? pos.quantity * pos.average_price),
    0
  );
  const totalEquity = currentCash + investedValue;
  const netPnl = totalEquity - initialCash;
  const netPnlPct = (netPnl / initialCash) * 100;

  return (
    <div className="space-y-6">
      {errorMsg && (
        <div className="p-4 bg-rose-950/60 border border-rose-800 rounded-xl text-rose-200 text-xs flex items-center justify-between">
          <span>{errorMsg}</span>
          <button
            onClick={fetchPortfolio}
            className="px-3 py-1 bg-rose-900 hover:bg-rose-800 text-white rounded font-medium text-xs transition"
          >
            Retry
          </button>
        </div>
      )}

      {/* Portfolio Header Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <div className="bg-[#0b0f19] border border-slate-800/80 p-5 rounded-2xl shadow-xl">
          <div className="text-[11px] text-slate-400 font-bold uppercase tracking-wider">Total Portfolio Equity</div>
          <div className="text-2xl font-black text-slate-100 font-mono mt-1">
            INR {totalEquity.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </div>
          <div className={`text-xs mt-1 font-bold font-mono flex items-center space-x-1 ${netPnl >= 0 ? "text-emerald-400" : "text-rose-400"}`}>
            {netPnl >= 0 ? <ArrowUpRight className="h-3.5 w-3.5" /> : <ArrowDownRight className="h-3.5 w-3.5" />}
            <span>{netPnl >= 0 ? "+" : ""}{netPnl.toLocaleString()} ({netPnlPct.toFixed(2)}%)</span>
          </div>
        </div>

        <div className="bg-[#0b0f19] border border-slate-800/80 p-5 rounded-2xl shadow-xl">
          <div className="text-[11px] text-slate-400 font-bold uppercase tracking-wider">Available Free Cash</div>
          <div className="text-2xl font-black text-emerald-400 font-mono mt-1">
            INR {currentCash.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </div>
          <div className="text-[10px] text-slate-500 mt-1">Unencumbered Purchasing Power</div>
        </div>

        <div className="bg-[#0b0f19] border border-slate-800/80 p-5 rounded-2xl shadow-xl">
          <div className="text-[11px] text-slate-400 font-bold uppercase tracking-wider">Invested Capital</div>
          <div className="text-2xl font-black text-sky-400 font-mono mt-1">
            INR {investedValue.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </div>
          <div className="text-[10px] text-slate-500 mt-1">{portfolio?.positions?.length || 0} Open Active Positions</div>
        </div>

        <div className="bg-[#0b0f19] border border-slate-800/80 p-5 rounded-2xl shadow-xl flex items-center justify-between">
          <div>
            <div className="text-[11px] text-slate-400 font-bold uppercase tracking-wider">Execution Broker</div>
            <div className="text-sm font-black text-slate-100 mt-1">Standalone Paper Engine</div>
            <div className="text-[10px] text-slate-500">Live Mark-to-Market</div>
          </div>
          <button
            onClick={fetchPortfolio}
            className="p-2.5 rounded-xl bg-slate-900 border border-slate-800 hover:bg-slate-800 text-slate-300 transition"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          </button>
        </div>
      </div>

      {actionMsg && (
        <div className="p-3.5 bg-emerald-950/60 border border-emerald-800/60 text-emerald-300 text-xs rounded-xl font-medium">
          {actionMsg}
        </div>
      )}

      {/* Positions Table */}
      <div className="bg-[#0b0f19] border border-slate-800/80 rounded-2xl overflow-hidden shadow-2xl">
        <div className="p-4 border-b border-slate-800/80 flex items-center justify-between">
          <h3 className="font-bold text-slate-100 text-sm tracking-tight">Active Paper Holdings</h3>
          <span className="text-[11px] text-slate-500 font-mono">Realtime Ledger Reconciliation</span>
        </div>

        <div className="md:hidden divide-y divide-slate-800">
          {(portfolio?.positions || []).map((pos) => (
            <div key={`card-${pos.id}`} className="px-4 py-3 flex items-center justify-between gap-3">
              <div>
                <div className="font-bold text-slate-100">{pos.symbol}</div>
                <div className="text-[11px] text-slate-400">{pos.style || "swing"} · {pos.quantity} @ INR {pos.average_price.toFixed(2)}</div>
              </div>
              <button onClick={() => handleSellPosition(pos)} className="text-xs text-rose-300 font-bold">Square off</button>
            </div>
          ))}
        </div>
        <div className="hidden md:block overflow-x-auto">
          <table className="w-full text-left text-sm text-slate-300">
            <thead className="bg-[#05070d] text-[11px] uppercase tracking-wider text-slate-400 border-b border-slate-800">
              <tr>
                <th className="px-5 py-3.5">Symbol</th>
                <th className="px-5 py-3.5">Quantity</th>
                <th className="px-5 py-3.5">Avg Cost</th>
                <th className="px-5 py-3.5">LTP / MTM</th>
                <th className="px-5 py-3.5">Unrealized P&L</th>
                <th className="px-5 py-3.5">Stop-Loss</th>
                <th className="px-5 py-3.5">Target</th>
                <th className="px-5 py-3.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 font-mono text-xs">
              {(portfolio?.positions || []).map((pos) => {
                const pnl = pos.unrealized_pnl ?? 0;
                const pnlPct = pos.unrealized_pnl_pct ?? 0;
                const mktVal = pos.market_value ?? pos.quantity * pos.average_price;
                return (
                <tr key={pos.id} className="hover:bg-slate-800/30 transition">
                  <td className="px-5 py-4 font-black text-slate-100 font-sans text-sm">
                    {pos.symbol}
                    {pos.price_status === "stale" && (
                      <span className="ml-2 text-[9px] bg-amber-950 text-amber-300 border border-amber-800 px-1.5 py-0.5 rounded uppercase">Stale</span>
                    )}
                  </td>
                  <td className="px-5 py-4 font-bold text-slate-200">{pos.quantity}</td>
                  <td className="px-5 py-4 text-slate-300">INR {pos.average_price.toFixed(2)}</td>
                  <td className="px-5 py-4 font-bold text-slate-100">
                    <div>INR {(pos.current_price ?? pos.average_price).toFixed(2)}</div>
                    <div className="text-[10px] text-slate-400">Val: INR {mktVal.toLocaleString()}</div>
                  </td>
                  <td className={`px-5 py-4 font-bold ${pnl >= 0 ? "text-emerald-400" : "text-rose-400"}`}>
                    {pnl >= 0 ? "+" : ""}INR {pnl.toLocaleString()} ({pnlPct.toFixed(2)}%)
                  </td>
                  <td className="px-5 py-4 text-rose-300">
                    {pos.stop_loss ? `INR ${pos.stop_loss}` : "—"}
                  </td>
                  <td className="px-5 py-4 text-emerald-400 font-bold">
                    {pos.target_price ? `INR ${pos.target_price}` : "—"}
                  </td>
                  <td className="px-5 py-4 text-right font-sans">
                    <button
                      onClick={() => handleSellPosition(pos)}
                      className="bg-rose-950/80 hover:bg-rose-900 border border-rose-800 text-rose-300 text-xs px-3 py-1.5 rounded-lg font-bold transition"
                    >
                      Square Off @ LTP
                    </button>
                  </td>
                </tr>
                );
              })}

              {(!portfolio?.positions || portfolio.positions.length === 0) && (
                <tr>
                  <td colSpan={8} className="px-5 py-10 text-center text-slate-500 font-sans">
                    No active positions currently open. Execute a recommendation from the &quot;Analysis&quot; tab to start paper trading.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Closed Trade Journal */}
      {journal && (
        <div className="bg-[#0b0f19] border border-slate-800/80 rounded-2xl overflow-hidden shadow-2xl">
          <div className="p-4 border-b border-slate-800/80 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="font-bold text-slate-100 text-sm tracking-tight">Paper Trade Journal</h3>
              <p className="text-[11px] text-slate-400">Closed trades net of estimated 0.03% Zerodha statutory/brokerage fees</p>
            </div>
            <div className="flex items-center space-x-4 text-xs font-mono">
              <span className="text-slate-400">Closed: <strong className="text-slate-100">{journal.total_closed}</strong></span>
              <span className="text-slate-400">Win Rate: <strong className="text-emerald-400">{journal.win_rate_pct}%</strong></span>
              <span className="text-slate-400">
                Realized:{" "}
                <strong className={journal.realized_pnl >= 0 ? "text-emerald-400" : "text-rose-400"}>
                  {journal.realized_pnl >= 0 ? "+" : ""}INR {journal.realized_pnl.toLocaleString()}
                </strong>
              </span>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-300">
              <thead className="bg-[#05070d] text-[11px] uppercase tracking-wider text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="px-5 py-3">Symbol</th>
                  <th className="px-5 py-3">Qty</th>
                  <th className="px-5 py-3">Entry</th>
                  <th className="px-5 py-3">Exit</th>
                  <th className="px-5 py-3">Fees</th>
                  <th className="px-5 py-3">Net P&L</th>
                  <th className="px-5 py-3">Return %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-mono text-xs">
                {journal.closed_trades.map((t, idx) => (
                  <tr key={idx} className="hover:bg-slate-800/30 transition">
                    <td className="px-5 py-3 font-sans font-bold text-slate-100">{t.symbol}</td>
                    <td className="px-5 py-3">{t.quantity}</td>
                    <td className="px-5 py-3">INR {t.entry_price}</td>
                    <td className="px-5 py-3">INR {t.exit_price}</td>
                    <td className="px-5 py-3 text-slate-400">INR {t.fees}</td>
                    <td className={`px-5 py-3 font-bold ${t.net_pnl >= 0 ? "text-emerald-400" : "text-rose-400"}`}>
                      {t.net_pnl >= 0 ? "+" : ""}INR {t.net_pnl.toLocaleString()}
                    </td>
                    <td className={`px-5 py-3 font-bold ${t.pnl_pct >= 0 ? "text-emerald-400" : "text-rose-400"}`}>
                      {t.pnl_pct >= 0 ? "+" : ""}{t.pnl_pct}%
                    </td>
                  </tr>
                ))}
                {journal.closed_trades.length === 0 && (
                  <tr>
                    <td colSpan={7} className="px-5 py-8 text-center text-slate-500 font-sans">
                      No closed paper trades yet. Square off a position to record realized performance.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
