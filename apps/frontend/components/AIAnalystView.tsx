"use client";

import React, { useState, useEffect } from "react";
import { api, ResearchResponse, InstrumentSummary } from "@/lib/api";
import { Bot, Sparkles, CheckCircle2, ShieldAlert, ArrowRight, Trash2 } from "lucide-react";

interface Props {
  onSelectStock: (symbol: string) => void;
}

interface ChatTurn {
  id: string;
  query: string;
  symbol?: string;
  response: ResearchResponse;
}

export default function AIAnalystView({ onSelectStock }: Props) {
  const [query, setQuery] = useState("");
  const [selectedSymbol, setSelectedSymbol] = useState<string>("");
  const [instruments, setInstruments] = useState<InstrumentSummary[]>([]);
  const [loading, setLoading] = useState(false);
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    api.getInstruments().then(setInstruments).catch(() => {});
  }, []);

  const runQuery = async (text: string, symOverride?: string) => {
    const trimmed = text.trim();
    if (!trimmed) return;
    const sym = symOverride !== undefined ? symOverride : selectedSymbol;
    setLoading(true);
    setErrorMsg(null);
    try {
      const data = await api.askResearchAgent(trimmed, sym || undefined);
      setTurns((prev) => [
        { id: `${Date.now()}`, query: trimmed, symbol: sym || undefined, response: data },
        ...prev,
      ]);
      setQuery("");
    } catch (err: unknown) {
      console.error(err);
      setErrorMsg(`Research Analyst error: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setLoading(false);
    }
  };

  const handleAsk = (e: React.FormEvent) => {
    e.preventDefault();
    runQuery(query);
  };

  const sampleQueries = [
    { label: "Top 5 Swings", text: "Find five Indian stocks with strong swing setups for the next 10 trading days", sym: "" },
    { label: "Deep-dive ICICI Bank", text: "Analyze ICICIBANK fundamentally and technically", sym: "ICICIBANK" },
    { label: "Deep-dive Reliance", text: "Analyze RELIANCE fundamentally and technically", sym: "RELIANCE" },
    { label: "Low-Debt Momentum", text: "Screen for low-debt companies above EMA 50 with bullish RSI", sym: "" },
  ];

  return (
    <div className="space-y-6">
      {/* Search Header Banner */}
      <div className="bg-[#0b0f19] border border-slate-800/80 p-6 rounded-2xl shadow-xl">
        <div className="flex items-center justify-between gap-4 mb-2">
          <div className="flex items-center space-x-3">
            <div className="p-2.5 bg-gradient-to-tr from-emerald-600 to-teal-400 rounded-xl text-slate-950 font-black shadow-lg shadow-emerald-500/20">
              <Bot className="h-6 w-6 stroke-[2.5]" />
            </div>
            <div>
              <h2 className="text-xl font-black text-slate-100 flex items-center space-x-2">
                <span>AI Quantitative Research Copilot</span>
                <span className="text-[10px] bg-emerald-950 text-emerald-400 border border-emerald-800/80 px-2 py-0.5 rounded font-mono font-bold">
                  100+ NSE STOCKS
                </span>
              </h2>
              <p className="text-xs text-slate-400">
                Pick a stock or ask a question — click any prompt below to run immediately.
              </p>
            </div>
          </div>

          {turns.length > 0 && (
            <button
              onClick={() => setTurns([])}
              className="flex items-center space-x-1.5 text-xs text-slate-400 hover:text-rose-300 bg-slate-900 border border-slate-800 px-3 py-1.5 rounded-lg transition"
            >
              <Trash2 className="h-3.5 w-3.5" />
              <span>Clear</span>
            </button>
          )}
        </div>

        {/* Input Form with Symbol Picker */}
        <form onSubmit={handleAsk} className="mt-4 flex flex-col sm:flex-row gap-2.5">
          <select
            value={selectedSymbol}
            onChange={(e) => setSelectedSymbol(e.target.value)}
            className="sm:w-48 bg-[#05070d] border border-slate-800 rounded-xl px-3 py-3 text-xs text-slate-200 font-bold focus:outline-none focus:border-emerald-500/80"
          >
            <option value="">All Stocks (Auto-Detect)</option>
            {instruments.map((inst) => (
              <option key={inst.symbol} value={inst.symbol}>
                {inst.symbol} ({inst.cap_tier || "LARGE"})
              </option>
            ))}
          </select>

          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask anything (e.g. Find top swing setups, or analyze DIXON)..."
            className="flex-1 bg-[#05070d] border border-slate-800 rounded-xl px-4 py-3 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-emerald-500/80 font-medium"
          />

          <button
            type="submit"
            disabled={loading || !query.trim()}
            className="flex items-center justify-center space-x-2 bg-gradient-to-r from-emerald-600 to-teal-500 hover:from-emerald-500 hover:to-teal-400 text-slate-950 px-6 py-3 rounded-xl font-black text-xs transition duration-150 shadow-lg shadow-emerald-500/20 disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4 fill-current" />
            <span>{loading ? "Analyzing..." : "Ask AI"}</span>
          </button>
        </form>

        {/* 1-Click Auto-Run Prompt Chips */}
        <div className="mt-3.5 flex flex-wrap items-center gap-2 text-xs">
          <span className="text-slate-500 text-[11px] uppercase tracking-wider font-bold mr-1">Quick Ask:</span>
          {sampleQueries.map((item, idx) => (
            <button
              key={idx}
              type="button"
              disabled={loading}
              onClick={() => runQuery(item.text, item.sym)}
              className="px-3 py-1.5 bg-[#05070d] border border-slate-800 hover:border-emerald-500/50 rounded-lg text-slate-300 hover:text-emerald-300 text-[11px] font-bold transition disabled:opacity-50"
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {errorMsg && (
        <div className="p-4 bg-rose-950/60 border border-rose-800 rounded-xl text-rose-200 text-xs">
          {errorMsg}
        </div>
      )}

      {/* Conversation Thread */}
      <div className="space-y-4">
        {turns.map((turn) => (
          <div key={turn.id} className="bg-[#0b0f19] border border-slate-800/80 rounded-2xl p-5 shadow-xl space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800/80 pb-3">
              <div className="text-xs font-bold text-slate-200">
                <span className="text-emerald-400 mr-2">You:</span>
                {turn.query}
                {turn.symbol && (
                  <span className="ml-2 text-[10px] px-2 py-0.5 rounded bg-slate-800 text-sky-300 font-mono">{turn.symbol}</span>
                )}
              </div>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-slate-900 border border-slate-800 text-slate-400">
                Regime: {turn.response.market_regime}
              </span>
            </div>

            <p className="text-sm text-slate-200 leading-relaxed">{turn.response.summary}</p>

            {turn.response.evidence_points.length > 0 && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                {turn.response.evidence_points.map((pt, i) => (
                  <div key={i} className="flex items-start space-x-2 text-xs text-slate-300 bg-[#05070d] border border-slate-800/80 rounded-lg p-2.5">
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 mt-0.5 shrink-0" />
                    <span>{pt}</span>
                  </div>
                ))}
              </div>
            )}

            {turn.response.candidate_shortlist.length > 0 && (
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-1">
                {turn.response.candidate_shortlist.map((c) => (
                  <div
                    key={c.symbol}
                    onClick={() => onSelectStock(c.symbol)}
                    className="cursor-pointer bg-[#05070d] border border-slate-800 hover:border-emerald-500/60 rounded-xl p-3.5 transition group"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-black text-slate-100 text-sm">{c.symbol}</span>
                      {c.signal && (
                        <span className="text-[10px] font-black px-2 py-0.5 rounded bg-emerald-950 text-emerald-400 border border-emerald-800">
                          {c.signal} {c.setup_score ? `· ${c.setup_score}` : ""}
                        </span>
                      )}
                    </div>
                    <div className="mt-2 space-y-1 text-[11px] font-mono text-slate-400">
                      {c.entry && <div>Entry: <strong className="text-slate-200">{c.entry}</strong></div>}
                      {c.stop_loss && <div>SL: <strong className="text-rose-400">{c.stop_loss}</strong></div>}
                      {c.target && <div>Target: <strong className="text-emerald-400">{c.target}</strong></div>}
                    </div>
                    <div className="mt-2.5 pt-2 border-t border-slate-800/80 flex items-center justify-end text-[11px] text-emerald-400 font-bold">
                      <span>Open Chart</span>
                      <ArrowRight className="h-3 w-3 ml-1 group-hover:translate-x-0.5 transition" />
                    </div>
                  </div>
                ))}
              </div>
            )}

            <div className="flex items-center space-x-2 text-[11px] text-slate-400 bg-slate-900/50 rounded-lg p-2.5">
              <ShieldAlert className="h-3.5 w-3.5 text-amber-400 shrink-0" />
              <span>{turn.response.risk_assessment}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
