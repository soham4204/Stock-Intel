"use client";

import React, { useEffect, useState } from "react";
import { TrendingUp, Activity, BarChart3, LineChart, Wallet, Bot, ChevronUp, ChevronDown, Radio } from "lucide-react";
import { api, MarketIndexData } from "@/lib/api";

interface Props {
  activeTab: "analysis" | "screener" | "backtest" | "paper" | "ai";
  setActiveTab: (tab: "analysis" | "screener" | "backtest" | "paper" | "ai") => void;
}

export default function Header({ activeTab, setActiveTab }: Props) {
  const [regime, setRegime] = useState<string>("BULLISH_TREND");
  const [indices, setIndices] = useState<MarketIndexData[]>([
    { name: "NIFTY 50", symbol: "^NSEI", price: 23960.60, change: 149.75, change_percent: 0.63 },
    { name: "BANK NIFTY", symbol: "^NSEBANK", price: 51240.30, change: 280.10, change_percent: 0.55 },
    { name: "INDIA VIX", symbol: "^INDIAVIX", price: 13.45, change: -0.42, change_percent: -3.02 },
    { name: "SENSEX", symbol: "^BSESN", price: 79120.40, change: 410.20, change_percent: 0.52 },
  ]);

  useEffect(() => {
    api.getMarketRegime()
      .then((res) => setRegime(res.regime))
      .catch(() => setRegime("RANGEBOUND"));

    const fetchIndices = () => {
      api.getMarketIndices()
        .then((data) => {
          if (data && data.length > 0 && data.some((d) => d.price > 0)) {
            setIndices(data);
          }
        })
        .catch(() => {});
    };

    fetchIndices();
    const timer = setInterval(fetchIndices, 60000); // refresh every minute
    return () => clearInterval(timer);
  }, []);

  return (
    <header className="sticky top-0 z-50 border-b border-slate-800/80 bg-[#06080f]/90 backdrop-blur-md">
      {/* Top Index Ticker Bar */}
      <div className="border-b border-slate-800/50 bg-[#03050a] px-4 py-1 text-[11px] text-slate-400">
        <div className="max-w-7xl mx-auto flex items-center justify-between overflow-x-auto gap-6 whitespace-nowrap">
          <div className="flex items-center space-x-6">
            {indices.map((idx) => {
              const isPositive = idx.change_percent >= 0;
              return (
                <div key={idx.symbol} className="flex items-center space-x-1.5">
                  <span className="font-semibold text-slate-300">{idx.name}</span>
                  <span className="text-slate-100 font-mono">
                    {idx.price > 0 ? idx.price.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : "..."}
                  </span>
                  <span
                    className={`font-mono flex items-center text-[10px] ${
                      isPositive ? "text-emerald-400" : "text-rose-400"
                    }`}
                  >
                    {isPositive ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
                    {isPositive ? "+" : ""}
                    {idx.change_percent.toFixed(2)}%
                  </span>
                </div>
              );
            })}
          </div>

          <div className="flex items-center space-x-3 text-[10px] text-slate-400">
            <span className="flex items-center space-x-1 text-slate-300">
              <Radio className="h-2.5 w-2.5 text-emerald-400 animate-pulse" />
              <span>Delayed · Yahoo</span>
            </span>
            <span className="hidden sm:inline text-slate-600">|</span>
            <span className="hidden sm:inline font-mono">IST (UTC+5:30)</span>
          </div>
        </div>
      </div>

      {/* Main Navigation Bar */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        <div className="flex items-center space-x-3 cursor-pointer" onClick={() => setActiveTab("analysis")}>
          <div className="relative">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-tr from-emerald-600 to-teal-400 flex items-center justify-center shadow-lg shadow-emerald-500/20 text-slate-950 font-bold">
              <TrendingUp className="h-5 w-5 text-slate-950 stroke-[2.5]" />
            </div>
            <div className="absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full bg-emerald-400 ring-2 ring-[#06080f]" />
          </div>

          <div>
            <div className="flex items-center space-x-2">
              <h1 className="font-black text-slate-100 text-lg tracking-tight">StockIntel</h1>
              <span className="hidden sm:inline text-[10px] font-bold uppercase tracking-wider text-emerald-400 bg-emerald-950/80 border border-emerald-800/80 px-1.5 py-0.5 rounded">
                PRO TERMINAL
              </span>
            </div>
            <p className="hidden md:block text-[10px] text-slate-400 font-medium tracking-wide">
              NSE/BSE Quantitative Intelligence & Paper Engine
            </p>
          </div>
        </div>

        {/* Tab Controls */}
        <nav className="hidden md:flex items-center space-x-1 bg-slate-900/60 p-1 rounded-xl border border-slate-800/80 shadow-inner">
          <button
            onClick={() => setActiveTab("analysis")}
            className={`flex items-center space-x-2 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all duration-150 ${
              activeTab === "analysis"
                ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 shadow-sm"
                : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/40"
            }`}
          >
            <Activity className="h-3.5 w-3.5" />
            <span>Analysis</span>
          </button>

          <button
            onClick={() => setActiveTab("screener")}
            className={`flex items-center space-x-2 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all duration-150 ${
              activeTab === "screener"
                ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 shadow-sm"
                : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/40"
            }`}
          >
            <BarChart3 className="h-3.5 w-3.5" />
            <span>Screener</span>
          </button>

          <button
            onClick={() => setActiveTab("backtest")}
            className={`flex items-center space-x-2 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all duration-150 ${
              activeTab === "backtest"
                ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 shadow-sm"
                : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/40"
            }`}
          >
            <LineChart className="h-3.5 w-3.5" />
            <span>Backtesting</span>
          </button>

          <button
            onClick={() => setActiveTab("paper")}
            className={`flex items-center space-x-2 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all duration-150 ${
              activeTab === "paper"
                ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 shadow-sm"
                : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/40"
            }`}
          >
            <Wallet className="h-3.5 w-3.5" />
            <span>Paper Trading</span>
          </button>

          <button
            onClick={() => setActiveTab("ai")}
            className={`flex items-center space-x-2 px-3.5 py-1.5 rounded-lg text-xs font-bold transition-all duration-150 ${
              activeTab === "ai"
                ? "bg-gradient-to-r from-emerald-600 to-teal-500 text-slate-950 font-extrabold shadow-md shadow-emerald-500/20"
                : "text-emerald-400 hover:bg-emerald-950/40"
            }`}
          >
            <Bot className="h-3.5 w-3.5" />
            <span>AI Analyst</span>
          </button>
        </nav>

        {/* Market Regime Badge */}
        <div className="flex items-center space-x-2 bg-slate-900/80 border border-slate-800/80 px-2 py-1.5 rounded-lg">
          <span className="hidden sm:inline text-[11px] text-slate-400 font-medium">Regime:</span>
          <span
            className={`text-[10px] sm:text-xs font-black font-mono px-2 py-0.5 rounded tracking-wide ${
              regime.includes("BULLISH")
                ? "bg-emerald-950 text-emerald-400 border border-emerald-800"
                : regime.includes("BEARISH")
                ? "bg-rose-950 text-rose-400 border border-rose-800"
                : "bg-amber-950 text-amber-400 border border-amber-800"
            }`}
          >
            <span className="lg:hidden">{regime.includes("BULLISH") ? "BULL" : regime.includes("BEARISH") ? "BEAR" : "RANGE"}</span>
            <span className="hidden lg:inline">{regime}</span>
          </span>
        </div>
      </div>

      <nav className="md:hidden fixed bottom-0 inset-x-0 z-50 border-t border-slate-800 bg-[#06080f]/95 backdrop-blur-md">
        <div className="grid grid-cols-5">
          {([
            ["analysis", "Analysis", Activity],
            ["screener", "Screen", BarChart3],
            ["backtest", "Test", LineChart],
            ["paper", "Paper", Wallet],
            ["ai", "AI", Bot],
          ] as const).map(([id, label, Icon]) => (
            <button
              key={id}
              onClick={() => setActiveTab(id)}
              className={`flex flex-col items-center justify-center gap-1 py-2 min-h-14 text-[10px] font-semibold ${
                activeTab === id ? "text-emerald-400" : "text-slate-500"
              }`}
            >
              <Icon className="h-4 w-4" />
              <span>{label}</span>
            </button>
          ))}
        </div>
      </nav>
    </header>
  );
}
