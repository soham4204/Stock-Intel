"use client";

import React, { useState, useEffect } from "react";
import { api, ScreenerCandidate } from "@/lib/api";
import { Play, TrendingUp, ChevronRight, Filter, Search, SlidersHorizontal, CheckCircle2 } from "lucide-react";

interface Props {
  onSelectStock: (symbol: string, mode?: "swing" | "intraday") => void;
}

export default function ScreenerView({ onSelectStock }: Props) {
  const [candidates, setCandidates] = useState<ScreenerCandidate[]>([]);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [totalScanned, setTotalScanned] = useState(0);
  const [strategy, setStrategy] = useState<"swing_momentum" | "intraday_orb">("swing_momentum");
  const [capTier, setCapTier] = useState<"LARGE" | "MID" | "SMALL" | "ALL">("LARGE");
  const [minScore, setMinScore] = useState<number>(60);
  const [sectorFilter, setSectorFilter] = useState<string>("ALL");
  const [filterType, setFilterType] = useState<"ALL" | "BUY" | "WATCH">("ALL");
  const [searchTerm, setSearchTerm] = useState("");
  const [sortBy, setSortBy] = useState<"score" | "price" | "rsi" | "rr">("score");

  const applyPreset = (preset: {
    strategy: "swing_momentum" | "intraday_orb";
    capTier: "LARGE" | "MID" | "SMALL" | "ALL";
    minScore: number;
    signal: "ALL" | "BUY" | "WATCH";
  }) => {
    setStrategy(preset.strategy);
    setCapTier(preset.capTier);
    setMinScore(preset.minScore);
    setFilterType(preset.signal);
    handleRunScan(preset.strategy, preset.minScore, preset.capTier);
  };

  const handleRunScan = async (
    nextStrategy: "swing_momentum" | "intraday_orb" = strategy,
    nextMinScore: number = minScore,
    nextCapTier: "LARGE" | "MID" | "SMALL" | "ALL" = capTier
  ) => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await api.runScreener({
        strategy: nextStrategy,
        min_setup_score: nextMinScore,
        cap_tier: nextCapTier,
      });
      setCandidates(res.candidates);
      setTotalScanned(res.total_scanned);
    } catch (err: unknown) {
      console.error(err);
      setErrorMsg(`Could not connect to screener service (${err instanceof Error ? err.message : String(err)}). Ensure the backend is active.`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    handleRunScan(strategy, minScore, capTier);
  }, [strategy, capTier]);

  const sectors = Array.from(new Set(candidates.map((c) => c.sector || "Other"))).sort();

  const filteredCandidates = candidates
    .filter((c) => {
      const matchesFilter = filterType === "ALL" || c.signal === filterType;
      const matchesSearch = c.symbol.toLowerCase().includes(searchTerm.toLowerCase());
      const matchesSector = sectorFilter === "ALL" || (c.sector || "Other") === sectorFilter;
      return matchesFilter && matchesSearch && matchesSector;
    })
    .sort((a, b) => {
      if (sortBy === "price") return b.close - a.close;
      if (sortBy === "rsi") return (b.technical_indicators?.rsi_14 ?? 0) - (a.technical_indicators?.rsi_14 ?? 0);
      if (sortBy === "rr") return (b.proposal?.risk_reward ?? 0) - (a.proposal?.risk_reward ?? 0);
      return b.setup_score - a.setup_score;
    });

  const top3Trades = [...candidates]
    .filter((c) => c.signal === "BUY" || c.signal === "WATCH")
    .sort((a, b) => b.setup_score - a.setup_score)
    .slice(0, 3);

  return (
    <div className="space-y-6">
      {errorMsg && (
        <div className="p-4 bg-rose-950/60 border border-rose-800 rounded-xl text-rose-200 text-xs flex items-center justify-between">
          <span>{errorMsg}</span>
          <button
            onClick={() => handleRunScan(strategy, minScore)}
            className="px-3 py-1 bg-rose-900 hover:bg-rose-800 text-white rounded font-medium text-xs transition"
          >
            Retry Scan
          </button>
        </div>
      )}

      {/* Control Banner */}
      <div className="bg-[#0b0f19] border border-slate-800/80 p-6 rounded-2xl shadow-xl flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2">
            <h2 className="text-xl font-black text-slate-100 tracking-tight">Quantitative Swing Screener</h2>
            <span className="text-[10px] bg-emerald-950 text-emerald-400 border border-emerald-800/80 px-2 py-0.5 rounded font-mono font-bold">
              MTM-01 MOMENTUM
            </span>
          </div>
          <p className="text-xs text-slate-400 mt-1 max-w-2xl leading-relaxed">
            Continuously scans liquid NSE equities for momentum acceleration, trend alignment (Price &gt; EMA 50 &gt; EMA 200), RSI sweet spot (50–70), and institutional volume expansion.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <div className="flex items-center bg-[#05070d] border border-slate-800 rounded-xl p-1 text-xs font-bold">
            <button
              onClick={() => setStrategy("swing_momentum")}
              className={`px-3 py-1.5 rounded-lg transition ${
                strategy === "swing_momentum"
                  ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              Swing (1D)
            </button>
            <button
              onClick={() => setStrategy("intraday_orb")}
              className={`px-3 py-1.5 rounded-lg transition ${
                strategy === "intraday_orb"
                  ? "bg-sky-500/20 text-sky-300 border border-sky-500/40"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              Intraday (5m)
            </button>
          </div>

          <button
            onClick={() => handleRunScan(strategy, minScore)}
            disabled={loading}
            className="flex items-center space-x-2 bg-gradient-to-r from-emerald-600 to-teal-500 hover:from-emerald-500 hover:to-teal-400 text-slate-950 px-5 py-2.5 rounded-xl text-xs font-black transition duration-150 shadow-lg shadow-emerald-500/20 disabled:opacity-50"
          >
            <Play className="h-4 w-4 fill-current" />
            <span>{loading ? "Scanning Universe..." : "Trigger Full Scan"}</span>
          </button>
        </div>
      </div>

      {/* 1-Click Presets & Daily Best Trade Finder */}
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mr-1">Quick Presets:</span>
        <button
          onClick={() => applyPreset({ strategy: "swing_momentum", capTier: "ALL", minScore: 65, signal: "BUY" })}
          className="px-3 py-1.5 rounded-lg bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 text-xs font-bold hover:bg-emerald-500/25 transition"
        >
          Daily Best (All Caps)
        </button>
        <button
          onClick={() => applyPreset({ strategy: "swing_momentum", capTier: "LARGE", minScore: 60, signal: "ALL" })}
          className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-slate-300 text-xs font-bold hover:border-slate-700 transition"
        >
          Large Cap Swing
        </button>
        <button
          onClick={() => applyPreset({ strategy: "swing_momentum", capTier: "MID", minScore: 60, signal: "ALL" })}
          className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-slate-300 text-xs font-bold hover:border-slate-700 transition"
        >
          Midcap Breakouts
        </button>
        <button
          onClick={() => applyPreset({ strategy: "swing_momentum", capTier: "SMALL", minScore: 60, signal: "ALL" })}
          className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-slate-300 text-xs font-bold hover:border-slate-700 transition"
        >
          Smallcap Momentum
        </button>
        <button
          onClick={() => applyPreset({ strategy: "intraday_orb", capTier: "LARGE", minScore: 55, signal: "ALL" })}
          className="px-3 py-1.5 rounded-lg bg-sky-500/10 border border-sky-500/30 text-sky-300 text-xs font-bold hover:bg-sky-500/20 transition"
        >
          Intraday Movers (5m)
        </button>
      </div>

      {top3Trades.length > 0 && (
        <div className="bg-[#0b0f19] border border-emerald-500/30 rounded-2xl p-4 shadow-xl">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center space-x-2">
              <TrendingUp className="h-4 w-4 text-emerald-400" />
              <h3 className="text-sm font-black text-slate-100">Daily Best Trade Finder — Top {top3Trades.length} Setups</h3>
            </div>
            <span className="text-[11px] text-slate-400 font-mono">Click any card to open chart & execute</span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {top3Trades.map((c) => (
              <div
                key={`top-${c.symbol}`}
                onClick={() => onSelectStock(c.symbol, strategy === "intraday_orb" ? "intraday" : "swing")}
                className="cursor-pointer bg-[#05070d] border border-slate-800 hover:border-emerald-500/60 rounded-xl p-3.5 transition group"
              >
                <div className="flex items-center justify-between">
                  <div>
                    <span className="font-black text-slate-100 text-sm">{c.symbol}</span>
                    <span className="ml-2 text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-300 font-mono">{c.cap_tier || "LARGE"}</span>
                  </div>
                  <span className={`text-[10px] font-black px-2 py-0.5 rounded ${c.signal === "BUY" ? "bg-emerald-950 text-emerald-400 border border-emerald-700" : "bg-amber-950 text-amber-300 border border-amber-700"}`}>
                    {c.signal} · {c.setup_score}
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-2 mt-2.5 text-[11px] font-mono">
                  <div><span className="text-slate-500 block">Entry</span><strong className="text-slate-200">₹{c.proposal.entry.high}</strong></div>
                  <div><span className="text-slate-500 block">SL</span><strong className="text-rose-400">₹{c.proposal.stop_loss}</strong></div>
                  <div><span className="text-slate-500 block">Target</span><strong className="text-emerald-400">₹{c.proposal.targets[0]}</strong></div>
                </div>
                <div className="mt-2.5 pt-2 border-t border-slate-800/80 flex items-center justify-between text-[11px]">
                  <span className="text-slate-400 font-mono">R:R 1:{c.proposal.risk_reward} · Qty {c.proposal.suggested_quantity}</span>
                  <span className="text-emerald-400 font-bold group-hover:translate-x-0.5 transition">Open Chart →</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Filter & Search Bar */}
      <div className="flex flex-col sm:flex-row items-center justify-between gap-3 bg-[#0b0f19] border border-slate-800/80 p-3 rounded-xl">
        <div className="flex items-center space-x-2 w-full sm:w-72">
          <div className="relative w-full">
            <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-500" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Filter by symbol..."
              className="w-full bg-[#05070d] border border-slate-800 rounded-lg pl-9 pr-3 py-1.5 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-emerald-500/80 font-mono"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 self-end sm:self-auto text-xs font-bold">
          <div className="flex items-center space-x-2">
            <span className="text-slate-500 text-[11px] uppercase tracking-wider">Min Score: {minScore}</span>
            <input
              type="range"
              min={30}
              max={85}
              step={5}
              value={minScore}
              onChange={(e) => setMinScore(Number(e.target.value))}
              onMouseUp={() => handleRunScan(strategy, minScore)}
              className="w-24 accent-emerald-500"
            />
          </div>

          <select
            value={capTier}
            onChange={(e) => setCapTier(e.target.value as "LARGE" | "MID" | "SMALL" | "ALL")}
            className="bg-slate-900 border border-slate-800 rounded-lg px-2.5 py-1 text-xs text-slate-200 font-bold focus:outline-none focus:border-emerald-500/80"
          >
            <option value="LARGE">Large Cap (Nifty 50)</option>
            <option value="MID">Midcap (25)</option>
            <option value="SMALL">Smallcap (25)</option>
            <option value="ALL">All Caps (100)</option>
          </select>

          <select
            value={sectorFilter}
            onChange={(e) => setSectorFilter(e.target.value)}
            className="bg-slate-900 border border-slate-800 rounded-lg px-2.5 py-1 text-xs text-slate-300 focus:outline-none focus:border-emerald-500/80"
          >
            <option value="ALL">All Sectors</option>
            {sectors.map((sec) => (
              <option key={sec} value={sec}>{sec}</option>
            ))}
          </select>

          <div className="flex items-center space-x-2">
            <span className="text-slate-500 text-[11px] uppercase tracking-wider">Sort:</span>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as "score" | "price" | "rsi" | "rr")}
              className="bg-slate-900 border border-slate-800 rounded-lg px-2 py-1 text-xs text-slate-200 font-bold"
            >
              <option value="score">Score</option>
              <option value="price">Price</option>
              <option value="rsi">RSI</option>
              <option value="rr">Risk/Reward</option>
            </select>
          </div>

          <div className="flex items-center space-x-1.5">
            <span className="text-slate-500 text-[11px] uppercase tracking-wider mr-1">Signal:</span>
            {(["ALL", "BUY", "WATCH"] as const).map((t) => (
              <button
                key={t}
                onClick={() => setFilterType(t)}
                className={`px-3 py-1 rounded-lg text-xs transition ${
                  filterType === t
                    ? "bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 font-bold"
                    : "bg-slate-900 border border-slate-800 text-slate-400 hover:text-slate-200"
                }`}
              >
                {t}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Results Table */}
      <div className="bg-[#0b0f19] border border-slate-800/80 rounded-2xl overflow-hidden shadow-2xl">
        <div className="p-4 border-b border-slate-800/80 flex items-center justify-between text-xs text-slate-400">
          <span>Found <strong className="text-emerald-400">{filteredCandidates.length}</strong> qualified setups from {totalScanned} scanned stocks</span>
          <span className="font-mono text-[11px]">Sorted by Setup Conviction</span>
        </div>

        <div className="md:hidden divide-y divide-slate-800">
          {filteredCandidates.map((c) => (
            <button
              key={`card-${c.symbol}`}
              onClick={() => onSelectStock(c.symbol)}
              className="w-full text-left px-4 py-3 flex items-center justify-between gap-3"
            >
              <div>
                <div className="font-bold text-slate-100">{c.symbol}</div>
                <div className="text-[11px] text-slate-400">{c.signal} · INR {c.close}</div>
              </div>
              <div className="font-mono text-emerald-400">{c.setup_score}</div>
            </button>
          ))}
        </div>
        <div className="hidden md:block overflow-x-auto">
          <table className="w-full text-left text-sm text-slate-300">
            <thead className="bg-[#05070d] text-[11px] uppercase tracking-wider text-slate-400 border-b border-slate-800">
              <tr>
                <th className="px-5 py-3.5">Symbol</th>
                <th className="px-5 py-3.5">Last Price</th>
                <th className="px-5 py-3.5">Signal</th>
                <th className="px-5 py-3.5">Setup Score</th>
                <th className="px-5 py-3.5">RSI (14)</th>
                <th className="px-5 py-3.5">Volume Multiplier</th>
                <th className="px-5 py-3.5">Stop-Loss</th>
                <th className="px-5 py-3.5">Target 1</th>
                <th className="px-5 py-3.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 font-mono text-xs">
              {filteredCandidates.map((c) => (
                <tr key={c.symbol} className="hover:bg-slate-800/30 transition">
                  <td className="px-5 py-4 font-black text-slate-100 flex items-center space-x-2 font-sans">
                    <span className="text-sm">{c.symbol}</span>
                    <span className="text-[10px] bg-slate-800 text-slate-400 px-1.5 py-0.5 rounded font-mono font-normal">NSE</span>
                  </td>
                  <td className="px-5 py-4 font-bold text-slate-200">INR {c.close}</td>
                  <td className="px-5 py-4 font-sans">
                    <span
                      className={`px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider ${
                        c.signal === "BUY"
                          ? "bg-emerald-950 text-emerald-400 border border-emerald-700"
                          : "bg-amber-950 text-amber-400 border border-amber-700"
                      }`}
                    >
                      {c.signal}
                    </span>
                  </td>
                  <td className="px-5 py-4 font-sans">
                    <div className="flex items-center space-x-2.5">
                      <span className="font-extrabold text-slate-100 font-mono">{c.setup_score}</span>
                      <div className="w-16 bg-slate-900 h-1.5 rounded-full overflow-hidden border border-slate-800">
                        <div
                          className="bg-gradient-to-r from-emerald-500 to-teal-400 h-full rounded-full"
                          style={{ width: `${c.setup_score}%` }}
                        />
                      </div>
                    </div>
                  </td>
                  <td className="px-5 py-4 text-slate-300">{c.technical_indicators?.rsi_14 ?? "—"}</td>
                  <td className="px-5 py-4 text-sky-400 font-bold">
                    {c.technical_indicators?.volume_ratio ? `${c.technical_indicators.volume_ratio}x` : "1.0x"}
                  </td>
                  <td className="px-5 py-4 text-rose-300">INR {c.proposal.stop_loss}</td>
                  <td className="px-5 py-4 text-emerald-400 font-bold">INR {c.proposal.targets[0]}</td>
                  <td className="px-5 py-4 text-right font-sans">
                    <button
                      onClick={() => onSelectStock(c.symbol, strategy === "intraday_orb" ? "intraday" : "swing")}
                      className="text-xs text-emerald-400 hover:text-emerald-300 font-bold inline-flex items-center space-x-1 transition"
                    >
                      <span>Analyze</span>
                      <ChevronRight className="h-3.5 w-3.5" />
                    </button>
                  </td>
                </tr>
              ))}

              {filteredCandidates.length === 0 && !loading && (
                <tr>
                  <td colSpan={9} className="px-5 py-10 text-center text-slate-500 font-sans">
                    No candidates currently match the chosen filter. Trigger a scan above.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
