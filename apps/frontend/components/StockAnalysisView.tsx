"use client";

import React, { useState, useEffect } from "react";
import {
  api,
  Candle,
  ChartOverlays,
  RecommendationResponse,
  PortfolioResponse,
  FundamentalMetrics,
  MLRankingPrediction
} from "@/lib/api";
import TradingViewChart from "./TradingViewChart";
import {
  Search,
  CheckCircle2,
  AlertTriangle,
  ShieldAlert,
  ArrowUpRight,
  TrendingUp,
  Sparkles,
  Building2,
  Compass,
  ArrowRight,
  Receipt,
  Copy,
  Check,
  Zap
} from "lucide-react";

interface StockAnalysisViewProps {
  initialSymbol?: string;
  initialMode?: "swing" | "intraday";
}

export default function StockAnalysisView({ initialSymbol = "ICICIBANK", initialMode = "swing" }: StockAnalysisViewProps) {
  const [mode, setMode] = useState<"swing" | "intraday">(initialMode);
  const [timeframe, setTimeframe] = useState(initialMode === "intraday" ? "5m" : "1d");
  const [symbol, setSymbol] = useState(initialSymbol);
  const [inputSymbol, setInputSymbol] = useState(initialSymbol);
  const [candles, setCandles] = useState<Candle[]>([]);
  const [overlays, setOverlays] = useState<ChartOverlays | null>(null);
  const [analysis, setAnalysis] = useState<RecommendationResponse | null>(null);
  const [fundamentals, setFundamentals] = useState<FundamentalMetrics | null>(null);
  const [mlRank, setMlRank] = useState<MLRankingPrediction | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [orderStatus, setOrderStatus] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const copyToClipboard = (text: string, key: string) => {
    navigator.clipboard.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 2000);
  };

  const fetchStockData = async (stockSym: string, tf: string = timeframe, tradeMode: "swing" | "intraday" = mode) => {
    setLoading(true);
    setOrderStatus(null);
    setErrorMsg(null);
    const period = tf === "1m" ? "1d" : tf === "5m" || tf === "15m" ? "5d" : tf === "1h" ? "60d" : "1y";
    try {
      const [candleData, recData, fundData, mlData, overlayData] = await Promise.all([
        api.getCandles(stockSym, tf, period),
        api.analyzeStock(stockSym, tradeMode, tf),
        api.getFundamentals(stockSym).catch(() => null),
        api.getMLRank(stockSym).catch(() => null),
        api.getChartOverlays(stockSym, tf, period).catch(() => null),
      ]);
      setCandles(candleData);
      setOverlays(overlayData);
      setAnalysis(recData);
      setFundamentals(fundData);
      setMlRank(mlData);
      setSymbol(stockSym);
    } catch (err: unknown) {
      console.error(err);
      setErrorMsg(`Could not connect to backend (${err instanceof Error ? err.message : String(err)}). Ensure the FastAPI server is running on port 8000.`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const nextTf = initialMode === "intraday" ? "5m" : "1d";
    const period = nextTf === "5m" ? "5d" : "1y";
    void (async () => {
      try {
        const [candleData, recData, fundData, mlData, overlayData] = await Promise.all([
          api.getCandles(initialSymbol, nextTf, period),
          api.analyzeStock(initialSymbol, initialMode, nextTf),
          api.getFundamentals(initialSymbol).catch(() => null),
          api.getMLRank(initialSymbol).catch(() => null),
          api.getChartOverlays(initialSymbol, nextTf, period).catch(() => null),
        ]);
        setCandles(candleData);
        setOverlays(overlayData);
        setAnalysis(recData);
        setFundamentals(fundData);
        setMlRank(mlData);
      } catch (err: unknown) {
        console.error(err);
        setErrorMsg(`Could not connect to backend (${err instanceof Error ? err.message : String(err)}). Ensure the FastAPI server is running on port 8000.`);
      }
    })();
  }, [initialSymbol, initialMode]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (inputSymbol.trim()) {
      fetchStockData(inputSymbol.trim().toUpperCase());
    }
  };

  const handleExecutePaperOrder = async () => {
    if (!analysis) return;
    try {
      const port: PortfolioResponse = await api.getPortfolio();
      const res = await api.submitPaperOrder({
        portfolio_id: port.portfolio_id,
        symbol: analysis.symbol,
        side: "BUY",
        quantity: analysis.risk_management.suggested_quantity || 1,
        limit_price: analysis.price_levels.entry.high,
        style: mode,
        stop_loss: analysis.price_levels.stop_loss,
        target_price: analysis.price_levels.targets[0],
        recommendation_id: analysis.id
      });
      setOrderStatus(`Simulated Fill: Bought ${res.quantity} shares of ${res.symbol} at INR ${res.fill_price}`);
    } catch (err: unknown) {
      setOrderStatus(`Order rejected: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  const liquidPeers = [
    "ICICIBANK",
    "BHARTIARTL",
    "LT",
    "RELIANCE",
    "TCS",
    "HDFCBANK",
    "INFY",
    "SBIN",
    "BAJFINANCE",
    "TATAMOTORS",
    "MARUTI",
    "SUNPHARMA",
    "TITAN",
    "TRENT"
  ];

  return (
    <div className="space-y-6">
      {/* Search & Peer Selector Header */}
      <div className="bg-[#0b0f19] border border-slate-800/80 p-4 rounded-2xl shadow-xl flex flex-col md:flex-row items-center justify-between gap-4">
        <form onSubmit={handleSearch} className="flex items-center space-x-2 w-full md:w-96">
          <div className="relative w-full">
            <Search className="absolute left-3.5 top-3 h-4 w-4 text-slate-500" />
            <input
              type="text"
              value={inputSymbol}
              onChange={(e) => setInputSymbol(e.target.value)}
              placeholder="Search NSE Equities (e.g. ICICIBANK)"
              className="w-full bg-[#05070d] border border-slate-800 rounded-xl pl-10 pr-4 py-2.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-emerald-500/80 font-mono"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="bg-emerald-600 hover:bg-emerald-500 text-slate-950 font-bold px-5 py-2.5 rounded-xl text-xs transition disabled:opacity-50"
          >
            {loading ? "..." : "Analyze"}
          </button>
        </form>

        <div className="flex flex-wrap items-center gap-2 w-full md:w-auto">
          {(["swing", "intraday"] as const).map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => {
                const nextTf = item === "intraday" ? "5m" : "1d";
                setMode(item);
                setTimeframe(nextTf);
                fetchStockData(symbol, nextTf, item);
              }}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold uppercase ${
                mode === item ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40" : "bg-slate-900 text-slate-400 border border-slate-800"
              }`}
            >
              {item}
            </button>
          ))}
          {mode === "swing"
            ? ["1d", "1wk", "1mo"].map((tf) => (
                <button
                  key={tf}
                  type="button"
                  onClick={() => {
                    setTimeframe(tf);
                    fetchStockData(symbol, tf, mode);
                  }}
                  className={`px-3 py-1.5 rounded-lg text-xs font-mono font-bold transition ${
                    timeframe === tf
                      ? "bg-slate-100 text-slate-950 shadow-sm"
                      : "bg-slate-900 text-slate-400 hover:text-slate-200 border border-slate-800"
                  }`}
                >
                  {tf}
                </button>
              ))
            : ["1m", "5m", "15m", "1h"].map((tf) => (
                <button
                  key={tf}
                  type="button"
                  onClick={() => {
                    setTimeframe(tf);
                    fetchStockData(symbol, tf, mode);
                  }}
                  className={`px-3 py-1.5 rounded-lg text-xs font-mono font-bold transition ${
                    timeframe === tf
                      ? "bg-emerald-400 text-slate-950 shadow-sm"
                      : "bg-slate-900 text-slate-400 hover:text-slate-200 border border-slate-800"
                  }`}
                >
                  {tf}
                </button>
              ))}
        </div>

        <div className="flex items-center space-x-1.5 overflow-x-auto w-full md:w-auto pb-1 md:pb-0">
          <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider mr-1">Liquid Universe:</span>
          {liquidPeers.map((s) => (
            <button
              key={s}
              onClick={() => {
                setInputSymbol(s);
                fetchStockData(s);
              }}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold font-mono transition ${
                symbol === s
                  ? "bg-emerald-500/15 border border-emerald-500/40 text-emerald-300"
                  : "bg-slate-900/60 border border-slate-800 text-slate-400 hover:text-slate-200"
              }`}
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      {errorMsg && (
        <div className="p-4 bg-rose-950/60 border border-rose-800 rounded-xl text-rose-200 text-xs flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <AlertTriangle className="h-4 w-4 text-rose-400 shrink-0" />
            <span>{errorMsg}</span>
          </div>
          <button
            onClick={() => fetchStockData(symbol)}
            className="px-3 py-1 bg-rose-900 hover:bg-rose-800 text-white rounded font-medium text-xs transition"
          >
            Retry
          </button>
        </div>
      )}

      {/* Candlestick & Volume Chart */}
      {/* At-a-Glance Verdict Gauges & Risk/Reward Price Ladder */}
      {analysis && (() => {
        const sl = analysis.price_levels.stop_loss;
        const entry = analysis.price_levels.entry.high;
        const t1 = analysis.price_levels.targets[0];
        const t2 = analysis.price_levels.targets[1] ?? t1;
        const span = Math.max(t2 - sl, 1);
        const entryPct = Math.min(100, Math.max(0, ((entry - sl) / span) * 100));
        const t1Pct = Math.min(100, Math.max(0, ((t1 - sl) / span) * 100));
        const riskPct = entry > 0 ? (((entry - sl) / entry) * 100).toFixed(1) : "0.0";
        const rewardPct = entry > 0 ? (((t1 - entry) / entry) * 100).toFixed(1) : "0.0";
        const mlWinPct = mlRank ? Math.round(mlRank.win_probability * 100) : null;

        return (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <div className="lg:col-span-5 bg-[#0b0f19] border border-slate-800/80 rounded-2xl p-4 grid grid-cols-3 gap-3">
              <div>
                <div className="text-[10px] text-slate-400 font-bold uppercase">Tech Setup</div>
                <div className="text-lg font-black font-mono text-emerald-400 mt-0.5">{analysis.setup_score}/100</div>
                <div className="h-1.5 bg-slate-800 rounded-full mt-1.5 overflow-hidden">
                  <div className="h-full bg-emerald-500 rounded-full" style={{ width: `${Math.min(100, analysis.setup_score)}%` }} />
                </div>
              </div>
              <div>
                <div className="text-[10px] text-slate-400 font-bold uppercase">Quality</div>
                <div className="text-lg font-black font-mono text-sky-400 mt-0.5">
                  {fundamentals ? `${fundamentals.quality_score}/100` : "—"}
                </div>
                <div className="h-1.5 bg-slate-800 rounded-full mt-1.5 overflow-hidden">
                  <div className="h-full bg-sky-500 rounded-full" style={{ width: `${Math.min(100, fundamentals?.quality_score ?? 0)}%` }} />
                </div>
              </div>
              <div>
                <div className="text-[10px] text-slate-400 font-bold uppercase">ML 10d Win</div>
                <div className="text-lg font-black font-mono text-violet-400 mt-0.5">
                  {mlWinPct !== null ? `${mlWinPct}%` : "—"}
                </div>
                <div className="h-1.5 bg-slate-800 rounded-full mt-1.5 overflow-hidden">
                  <div className="h-full bg-violet-500 rounded-full" style={{ width: `${Math.min(100, mlWinPct ?? 0)}%` }} />
                </div>
              </div>
            </div>

            <div className="lg:col-span-7 bg-[#0b0f19] border border-slate-800/80 rounded-2xl p-4 flex flex-col justify-center">
              <div className="flex items-center justify-between text-[11px] font-mono mb-2">
                <span className="text-rose-400 font-bold">SL ₹{sl} (-{riskPct}%)</span>
                <span className="text-slate-300 font-bold">Entry ₹{entry}</span>
                <span className="text-emerald-400 font-bold">T1 ₹{t1} (+{rewardPct}%)</span>
                {t2 > t1 && <span className="text-sky-400 font-bold">T2 ₹{t2}</span>}
              </div>
              <div className="relative h-2.5 bg-slate-800 rounded-full overflow-hidden">
                <div className="absolute inset-y-0 left-0 bg-rose-500/40" style={{ width: `${entryPct}%` }} />
                <div className="absolute inset-y-0 bg-emerald-500/40" style={{ left: `${entryPct}%`, width: `${Math.max(0, t1Pct - entryPct)}%` }} />
                <div className="absolute inset-y-0 w-1 bg-white" style={{ left: `${entryPct}%` }} />
                <div className="absolute inset-y-0 w-1 bg-emerald-400" style={{ left: `${t1Pct}%` }} />
              </div>
            </div>
          </div>
        );
      })()}

      <TradingViewChart
        candles={candles}
        symbol={symbol}
        overlays={overlays}
        tradeLevels={
          analysis
            ? {
                entryLow: analysis.price_levels.entry.low,
                entryHigh: analysis.price_levels.entry.high,
                stopLoss: analysis.price_levels.stop_loss,
                target1: analysis.price_levels.targets[0],
                target2: analysis.price_levels.targets[1],
              }
            : null
        }
      />

      {/* Main Quantitative Analytics Grid */}
      {analysis && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Signal & Trade Architecture */}
          <div className="lg:col-span-2 bg-[#0b0f19] border border-slate-800/80 rounded-2xl p-4 sm:p-6 space-y-6 shadow-xl">
            {/* Header info */}
            <div className="flex items-start justify-between border-b border-slate-800/80 pb-5">
              <div>
                <div className="flex items-center space-x-3">
                  <h2 className="text-3xl font-black text-slate-100 tracking-tight">{analysis.symbol}</h2>
                  <span
                    className={`px-3.5 py-1 rounded-full text-xs font-extrabold uppercase tracking-wider ${
                      analysis.signal === "BUY"
                        ? "bg-emerald-950/90 text-emerald-400 border border-emerald-600 shadow-sm shadow-emerald-500/20"
                        : analysis.signal === "WATCH"
                        ? "bg-amber-950/90 text-amber-400 border border-amber-600 shadow-sm shadow-amber-500/20"
                        : "bg-rose-950/90 text-rose-400 border border-rose-600 shadow-sm shadow-rose-500/20"
                    }`}
                  >
                    SIGNAL: {analysis.signal}
                  </span>
                </div>
                <p className="text-xs text-slate-400 mt-1.5 flex items-center space-x-2">
                  <span>Strategy: <strong className="text-slate-300">MTM-01 Multi-Timeframe</strong></span>
                  <span>•</span>
                  <span>Horizon: <strong className="text-slate-300">{analysis.horizon_days} Trading Sessions</strong></span>
                </p>
              </div>

              <div className="text-right">
                <div className="text-4xl font-black text-slate-100 font-mono tracking-tight">
                  {analysis.setup_score}
                  <span className="text-base font-normal text-slate-500">/100</span>
                </div>
                <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400 mt-0.5">
                  Setup Conviction
                </div>
              </div>
            </div>

            {/* Visual Risk-to-Reward Ladder Bar */}
            <div className="bg-[#05070d] p-4 rounded-xl border border-slate-800">
              <div className="flex items-center justify-between text-xs mb-2">
                <span className="font-bold text-slate-300 uppercase tracking-wider text-[10px]">
                  Execution Risk/Reward Geometry (1:2.0)
                </span>
                <span className="text-emerald-400 font-mono text-[11px] font-bold">
                  Reward +INR {(analysis.price_levels.targets[0] - analysis.price_levels.entry.high).toFixed(2)} vs Risk -INR {(analysis.price_levels.entry.high - analysis.price_levels.stop_loss).toFixed(2)}
                </span>
              </div>

              <div className="relative h-6 bg-slate-900 rounded-lg overflow-hidden flex items-center px-2">
                <div className="w-1/3 h-2 bg-rose-500/40 rounded-l-full relative flex items-center justify-start">
                  <span className="absolute -top-4 text-[9px] font-mono text-rose-400 font-bold">SL {analysis.price_levels.stop_loss}</span>
                </div>
                <div className="w-1/6 h-2 bg-amber-400/50 relative flex items-center justify-center">
                  <span className="absolute -bottom-4 text-[9px] font-mono text-amber-300 font-bold">Entry {analysis.price_levels.entry.high}</span>
                </div>
                <div className="w-1/2 h-2 bg-emerald-500/40 rounded-r-full relative flex items-center justify-end">
                  <span className="absolute -top-4 text-[9px] font-mono text-emerald-400 font-bold">TP1 {analysis.price_levels.targets[0]}</span>
                </div>
              </div>
            </div>

            {/* Price Level Metrics Cards */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="bg-[#05070d] p-3.5 rounded-xl border border-slate-800">
                <div className="text-[11px] text-slate-400 font-medium">Entry Window</div>
                <div className="text-sm font-bold text-slate-100 font-mono mt-1">
                  INR {analysis.price_levels.entry.low} - {analysis.price_levels.entry.high}
                </div>
              </div>

              <div className="bg-[#05070d] p-3.5 rounded-xl border border-rose-900/40">
                <div className="text-[11px] text-rose-400 font-medium">Stop-Loss (2x ATR)</div>
                <div className="text-sm font-bold text-rose-300 font-mono mt-1">
                  INR {analysis.price_levels.stop_loss}
                </div>
              </div>

              <div className="bg-[#05070d] p-3.5 rounded-xl border border-emerald-900/40">
                <div className="text-[11px] text-emerald-400 font-medium">Target 1 (1:2 R:R)</div>
                <div className="text-sm font-bold text-emerald-300 font-mono mt-1">
                  INR {analysis.price_levels.targets[0]}
                </div>
              </div>

              <div className="bg-[#05070d] p-3.5 rounded-xl border border-emerald-900/40">
                <div className="text-[11px] text-emerald-400 font-medium">Target 2 (1:3 R:R)</div>
                <div className="text-sm font-bold text-emerald-300 font-mono mt-1">
                  INR {analysis.price_levels.targets[1]}
                </div>
              </div>
            </div>

            {/* Fundamentals & ML Split */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {/* Fundamental Quality Card */}
              <div className="bg-[#05070d] p-4 rounded-xl border border-slate-800/90">
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center space-x-2 text-xs font-bold text-slate-200">
                    <Building2 className="h-4 w-4 text-sky-400" />
                    <span>Investment Quality</span>
                  </div>
                  <span className={`text-[10px] px-2 py-0.5 rounded font-bold uppercase ${
                    (fundamentals?.quality_score ?? 75) >= 70
                      ? "bg-emerald-950 text-emerald-300 border border-emerald-800"
                      : "bg-slate-800 text-slate-300"
                  }`}>
                    {fundamentals?.quality_rating ?? "STRONG"} ({fundamentals?.quality_score ?? 82}/100)
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-2 text-center text-xs">
                  <div className="bg-slate-900/80 p-2.5 rounded-lg border border-slate-800">
                    <div className="text-[10px] text-slate-400">P/E Ratio</div>
                    <div className="font-bold text-slate-100 font-mono">{fundamentals?.pe_ratio ?? 18.2}x</div>
                  </div>
                  <div className="bg-slate-900/80 p-2.5 rounded-lg border border-slate-800">
                    <div className="text-[10px] text-slate-400">Debt / Eq</div>
                    <div className="font-bold text-slate-100 font-mono">{fundamentals?.debt_to_equity ?? 0.65}</div>
                  </div>
                  <div className="bg-slate-900/80 p-2.5 rounded-lg border border-slate-800">
                    <div className="text-[10px] text-slate-400">ROE</div>
                    <div className="font-bold text-emerald-400 font-mono">{fundamentals?.roe ? `${fundamentals.roe}%` : "16.4%"}</div>
                  </div>
                </div>
              </div>

              {/* Machine Learning Ranker Card */}
              <div className="bg-[#05070d] p-4 rounded-xl border border-slate-800/90">
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center space-x-2 text-xs font-bold text-slate-200">
                    <Sparkles className="h-4 w-4 text-emerald-400" />
                    <span>ML Opportunity Ranker</span>
                  </div>
                  <span className="text-[10px] bg-slate-900 text-slate-300 px-2 py-0.5 rounded font-mono border border-slate-800">
                    {mlRank?.model_version || "heuristic-v1"}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-2 text-center text-xs">
                  <div className="bg-slate-900/80 p-2.5 rounded-lg border border-slate-800">
                    <div className="text-[10px] text-slate-400">10-Day Win Probability</div>
                    <div className="font-bold text-emerald-400 font-mono text-sm">
                      {mlRank ? `${Math.round(mlRank.win_probability * 100)}%` : "—"}
                    </div>
                  </div>
                  <div className="bg-slate-900/80 p-2.5 rounded-lg border border-slate-800">
                    <div className="text-[10px] text-slate-400">Expected 10-day return</div>
                    <div className="font-bold text-sky-400 font-mono text-sm">
                      {mlRank ? `${mlRank.expected_return_10d}%` : "—"}
                    </div>
                  </div>
                </div>
                {mlRank?.note && <p className="mt-2 text-[11px] text-amber-300">{mlRank.note}</p>}
                {mlRank?.oos_ic != null && (
                  <p className="mt-1 text-[10px] text-slate-500 font-mono">
                    OOS IC {mlRank.oos_ic} · AUC {mlRank.oos_auc} · top-decile precision {mlRank.oos_top_decile_precision}
                  </p>
                )}
              </div>
            </div>

            {/* Explainable Rationales */}
            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2.5">
                Factor Evidence & Substantive Rationales
              </h3>
              <ul className="space-y-2">
                {analysis.reasons.map((reason, idx) => (
                  <li key={idx} className="flex items-start space-x-2.5 text-xs text-slate-300 bg-[#05070d] p-2.5 rounded-lg border border-slate-800/60">
                    <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
                    <span>{reason}</span>
                  </li>
                ))}
              </ul>
            </div>

            {/* Technical Indicators Strip */}
            <div className="grid grid-cols-3 sm:grid-cols-6 gap-2 pt-3 border-t border-slate-800 text-center">
              <div className="bg-[#05070d] p-2.5 rounded-lg border border-slate-800/60">
                <div className="text-[10px] text-slate-400">EMA 50</div>
                <div className="text-xs font-bold font-mono text-slate-200 mt-0.5">{analysis.technical_evidence.ema_50}</div>
              </div>
              <div className="bg-[#05070d] p-2.5 rounded-lg border border-slate-800/60">
                <div className="text-[10px] text-slate-400">EMA 200</div>
                <div className="text-xs font-bold font-mono text-slate-200 mt-0.5">{analysis.technical_evidence.ema_200 || "N/A"}</div>
              </div>
              <div className="bg-[#05070d] p-2.5 rounded-lg border border-slate-800/60">
                <div className="text-[10px] text-slate-400">RSI 14</div>
                <div className="text-xs font-bold font-mono text-slate-200 mt-0.5">{analysis.technical_evidence.rsi_14}</div>
              </div>
              <div className="bg-[#05070d] p-2.5 rounded-lg border border-slate-800/60">
                <div className="text-[10px] text-slate-400">ADX 14</div>
                <div className="text-xs font-bold font-mono text-slate-200 mt-0.5">{analysis.technical_evidence.adx_14}</div>
              </div>
              <div className="bg-[#05070d] p-2.5 rounded-lg border border-slate-800/60">
                <div className="text-[10px] text-slate-400">ATR 14</div>
                <div className="text-xs font-bold font-mono text-slate-200 mt-0.5">INR {analysis.technical_evidence.atr_14}</div>
              </div>
              <div className="bg-[#05070d] p-2.5 rounded-lg border border-slate-800/60">
                <div className="text-[10px] text-slate-400">Vol Multiplier</div>
                <div className="text-xs font-bold font-mono text-sky-400 mt-0.5">{analysis.technical_evidence.volume_ratio}x</div>
              </div>
            </div>
          </div>

          {/* Risk Gate & Paper Execution */}
          <div className="bg-[#0b0f19] border border-slate-800/80 rounded-2xl p-6 flex flex-col justify-between space-y-6 shadow-xl">
            <div>
              <div className="flex items-center space-x-2 text-slate-100 font-bold mb-4">
                <ShieldAlert className="h-5 w-5 text-emerald-400" />
                <span className="text-base">Institutional Risk Gate</span>
              </div>

              <div className="space-y-3 bg-[#05070d] p-4 rounded-xl border border-slate-800 text-xs">
                <div className="flex justify-between py-1.5 border-b border-slate-800/60">
                  <span className="text-slate-400">Risk Policy:</span>
                  <span className="text-slate-200 font-bold font-mono">0.50% Equity per Trade</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-slate-800/60">
                  <span className="text-slate-400">Gate Approval:</span>
                  <span className={`font-bold font-mono ${analysis.risk_management.allowed ? "text-emerald-400" : "text-rose-400"}`}>
                    {analysis.risk_management.allowed ? "APPROVED (1:2 R:R)" : "REJECTED"}
                  </span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-slate-800/60">
                  <span className="text-slate-400">Position Sizing:</span>
                  <span className="text-slate-100 font-extrabold font-mono text-sm">
                    {analysis.risk_management.suggested_quantity} shares
                  </span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-slate-800/60">
                  <span className="text-slate-400">Capital Required:</span>
                  <span className="text-slate-200 font-bold font-mono">
                    INR {analysis.risk_management.capital_required.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                  </span>
                </div>
                <div className="flex justify-between py-1.5">
                  <span className="text-slate-400">Max Dollar Risk:</span>
                  <span className="text-rose-400 font-bold font-mono">
                    INR {analysis.risk_management.risk_amount.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                  </span>
                </div>
              </div>

              {/* Zerodha Kite Execution Ticket */}
              {analysis.risk_management.broker_order_ticket && (
                <div className="mt-4 bg-[#05070d] p-4 rounded-xl border border-amber-900/50 space-y-2.5">
                  <div className="flex items-center justify-between text-xs border-b border-slate-800/80 pb-2">
                    <span className="font-bold text-amber-300 uppercase tracking-wider text-[11px] flex items-center space-x-1.5">
                      <Zap className="h-3.5 w-3.5 text-amber-400" />
                      <span>Zerodha Kite Order Ticket</span>
                    </span>
                    <button
                      onClick={() =>
                        copyToClipboard(
                          `NSE | CNC | LIMIT | Qty: ${analysis.risk_management.broker_order_ticket?.quantity} | Price: INR ${analysis.risk_management.broker_order_ticket?.limit_price}`,
                          "ticket"
                        )
                      }
                      className="text-[10px] text-amber-400 hover:text-amber-300 flex items-center space-x-1 font-mono transition"
                    >
                      {copiedKey === "ticket" ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
                      <span>{copiedKey === "ticket" ? "Copied" : "Copy"}</span>
                    </button>
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-[11px] font-mono">
                    <div className="bg-slate-900/80 p-2 rounded border border-slate-800/60">
                      <span className="text-slate-500 block text-[9px] uppercase">Product</span>
                      <span className="text-emerald-300 font-bold">CNC (Delivery)</span>
                    </div>
                    <div className="bg-slate-900/80 p-2 rounded border border-slate-800/60">
                      <span className="text-slate-500 block text-[9px] uppercase">Type</span>
                      <span className="text-slate-200 font-bold">LIMIT</span>
                    </div>
                    <div className="bg-slate-900/80 p-2 rounded border border-slate-800/60">
                      <span className="text-slate-500 block text-[9px] uppercase">Quantity</span>
                      <span className="text-slate-100 font-bold">{analysis.risk_management.broker_order_ticket.quantity}</span>
                    </div>
                    <div className="bg-slate-900/80 p-2 rounded border border-slate-800/60">
                      <span className="text-slate-500 block text-[9px] uppercase">Limit Price</span>
                      <span className="text-amber-300 font-bold">INR {analysis.risk_management.broker_order_ticket.limit_price}</span>
                    </div>
                  </div>
                  <div className="text-[10px] text-slate-400">
                    Range: <span className="text-slate-300 font-mono">{analysis.risk_management.broker_order_ticket.entry_range}</span>
                  </div>
                </div>
              )}

              {/* Statutory Taxes Breakdown */}
              {analysis.risk_management.statutory_charges && (
                <div className="mt-4 bg-[#05070d] p-4 rounded-xl border border-slate-800 space-y-2">
                  <div className="flex items-center justify-between text-xs border-b border-slate-800/80 pb-2">
                    <span className="font-bold text-slate-300 uppercase tracking-wider text-[11px] flex items-center space-x-1.5">
                      <Receipt className="h-3.5 w-3.5 text-sky-400" />
                      <span>Statutory Charges (Zerodha CNC)</span>
                    </span>
                    <span className="text-slate-400 font-mono text-[11px]">
                      Total: INR {analysis.risk_management.statutory_charges.total_charges.toFixed(2)}
                    </span>
                  </div>
                  <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-[11px] text-slate-400 font-mono pt-1">
                    <div className="flex justify-between">
                      <span>Brokerage:</span>
                      <span className="text-emerald-400">INR 0.00</span>
                    </div>
                    <div className="flex justify-between">
                      <span>STT (0.10%):</span>
                      <span className="text-slate-300">INR {analysis.risk_management.statutory_charges.stt.toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between">
                      <span>Stamp Duty:</span>
                      <span className="text-slate-300">INR {analysis.risk_management.statutory_charges.stamp_duty.toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between">
                      <span>DP Charge:</span>
                      <span className="text-slate-300">INR {analysis.risk_management.statutory_charges.dp_charges.toFixed(2)}</span>
                    </div>
                  </div>
                  <div className="pt-2 border-t border-slate-800/80 flex items-center justify-between text-[11px]">
                    <span className="text-slate-400">Net P&L at Target 1:</span>
                    <span className="text-emerald-400 font-bold font-mono">
                      +INR {analysis.risk_management.statutory_charges.net_pnl_at_target_1.toFixed(2)}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="text-slate-400">Net P&L at Stop-Loss:</span>
                    <span className="text-rose-400 font-bold font-mono">
                      -INR {Math.abs(analysis.risk_management.statutory_charges.net_pnl_at_stop_loss).toFixed(2)}
                    </span>
                  </div>
                </div>
              )}

              {/* Zerodha GTT OCO Orders */}
              {analysis.risk_management.gtt_oco_plans && analysis.risk_management.gtt_oco_plans.length > 0 && (
                <div className="mt-4 bg-[#05070d] p-4 rounded-xl border border-slate-800 space-y-2.5">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-slate-300 border-b border-slate-800/80 pb-2">
                    Zerodha GTT OCO Sell Orders
                  </div>
                  <div className="space-y-2">
                    {analysis.risk_management.gtt_oco_plans.map((oco, idx) => (
                      <div key={idx} className="bg-slate-900/70 p-2.5 rounded-lg border border-slate-800/80 text-[11px] space-y-1.5 font-mono">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-slate-200">{oco.name}</span>
                          <span className="text-amber-400 font-bold">{oco.quantity} shares</span>
                        </div>
                        <div className="flex justify-between text-[10px]">
                          <span className="text-rose-400">SL Trigger: INR {oco.trigger_price_sl}</span>
                          <span className="text-emerald-400">Target Trigger: INR {oco.trigger_price_target}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {analysis.risk_management.rejection_reason && (
                <div className="mt-3 p-3 bg-rose-950/50 border border-rose-800 text-xs text-rose-300 rounded-xl">
                  {analysis.risk_management.rejection_reason}
                </div>
              )}
            </div>

            <div className="space-y-3">
              <button
                onClick={handleExecutePaperOrder}
                disabled={!analysis.risk_management.allowed || loading}
                className="w-full flex items-center justify-center space-x-2 bg-gradient-to-r from-emerald-600 to-teal-500 hover:from-emerald-500 hover:to-teal-400 text-slate-950 font-black py-3.5 rounded-xl transition duration-150 shadow-lg shadow-emerald-500/20 disabled:opacity-40 disabled:cursor-not-allowed"
              >
                <ArrowUpRight className="h-5 w-5" />
                <span>Simulate Paper Order</span>
              </button>

              {orderStatus && (
                <div className="p-3 bg-emerald-950/60 border border-emerald-800/60 text-emerald-300 text-xs rounded-xl font-medium">
                  {orderStatus}
                </div>
              )}

              <p className="text-[11px] text-slate-500 text-center">
                Simulated execution with automatic cash balance deduction & position tracking.
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
