"use client";

import React, { useState } from "react";
import Header from "@/components/Header";
import StockAnalysisView from "@/components/StockAnalysisView";
import ScreenerView from "@/components/ScreenerView";
import BacktestView from "@/components/BacktestView";
import PaperPortfolioView from "@/components/PaperPortfolioView";
import AIAnalystView from "@/components/AIAnalystView";

export default function Home() {
  const [activeTab, setActiveTab] = useState<"analysis" | "screener" | "backtest" | "paper" | "ai">("analysis");
  const [selectedStock, setSelectedStock] = useState<string>("ICICIBANK");
  const [selectedMode, setSelectedMode] = useState<"swing" | "intraday">("swing");

  const handleSelectStock = (symbol: string, mode: "swing" | "intraday" = "swing") => {
    setSelectedStock(symbol);
    setSelectedMode(mode);
    setActiveTab("analysis");
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col font-sans selection:bg-emerald-500 selection:text-black">
      <Header activeTab={activeTab} setActiveTab={setActiveTab} />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 pb-24 md:pb-8">
        {activeTab === "analysis" && (
          <StockAnalysisView
            key={`${selectedStock}-${selectedMode}`}
            initialSymbol={selectedStock}
            initialMode={selectedMode}
          />
        )}
        {activeTab === "screener" && (
          <ScreenerView
            onSelectStock={handleSelectStock}
          />
        )}
        {activeTab === "backtest" && <BacktestView />}
        {activeTab === "paper" && <PaperPortfolioView />}
        {activeTab === "ai" && (
          <AIAnalystView
            onSelectStock={handleSelectStock}
          />
        )}
      </main>

      <footer className="border-t border-slate-900 bg-slate-950 py-4 text-center text-xs text-slate-500">
        Personal AI-Powered Indian Stock Intelligence Platform • Built for NSE/BSE Swing Research & Simulated Paper Execution
      </footer>
    </div>
  );
}
