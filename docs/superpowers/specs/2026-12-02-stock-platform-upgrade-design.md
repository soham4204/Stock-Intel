# Stock Intelligence Platform — Technical & UI/UX Upgrade Design

**Date:** 2026-12-02  
**Status:** Approved (Builder Calls Settled)  
**Scope:** Full-stack upgrade of `apps/backend` (FastAPI + SQLite + `yfinance` + LightGBM) and `apps/frontend` (Next.js + Tailwind v4 + `lightweight-charts`)

---

## 1. Intent & Why

The platform currently provides a working 5-tab Indian equity terminal (`Analysis`, `Screener`, `Backtest`, `Paper Portfolio`, `AI Analyst`) using free data (`yfinance`), local LightGBM models, and SQLite. However, several technical shortcuts and UI/UX disconnects limit daily usability:

- The screener only scans the first 10 of 50 Nifty stocks sequentially on daily bars (`1d`) with no intraday mode or filter controls.
- The chart (`TradingViewChart`) displays only candlesticks and volume—none of the computed EMAs, VWAP, or recommendation entry/stop-loss/target levels are visible on the chart.
- The Paper Portfolio computes portfolio value from cost basis (`average_price`) rather than latest market prices, and square-off orders use a hardcoded `average_price * 1.02`.
- The AI Analyst only detects 8 hardcoded stock symbols from free-text queries and lacks full-universe awareness.
- Backtest results are tabular only, with no equity curve visualization.

This upgrade turns the app into a cohesive, trustworthy, zero-cost research and paper-trading terminal for NSE/BSE swing and intraday workflows.

---

## 2. Goals, Non-Goals & Anti-Goals

### Goals
1. **100% Free Operation:** Zero paid market-data subscriptions, zero mandatory broker API keys, zero cloud infra required. Works out of the box locally on Windows.
2. **Reliable, Fast Market Data & Full-Universe Screening:** Scan all 50+ Nifty instruments concurrently with in-memory TTL caching to avoid `yfinance` rate limits, supporting both `swing_momentum` (`1d`) and `intraday_orb` (`5m`) strategies.
3. **Visual Signal Transparency on Charts:** Render EMA 20/50/200, session VWAP (for intraday), and Entry Zone / Stop-Loss / Target 1 & 2 price lines directly on `TradingViewChart` with toggleable overlays.
4. **Accurate Paper Trading & Journal Loop:** Mark-to-market Paper Portfolio positions using latest cached/fetched quotes, execute square-off at current LTP, and track closed-trade performance (win rate, profit factor, realized P&L).
5. **Visual Backtesting & Smarter AI Analyst:** Add an equity curve chart to `BacktestView`, and resolve any NSE instrument in `AIResearchAnalyst` (plus optional free Groq narration when `GROQ_API_KEY` is configured, with deterministic fallback).

### Non-Goals
- **Live Broker Order Execution:** Direct automated order placement on Zerodha Kite (Kite Connect API is paid and out of scope; Zerodha execution remains a copy-ready CNC/MIS + GTT checklist).
- **Paid Tick-by-Tick WebSocket Feeds:** Sub-second tick streaming via paid vendor feeds.
- **Multi-User Auth / Cloud Deployment:** Remains a single-user local personal terminal.

### Anti-Goals
- Do not break out-of-the-box startup when `GROQ_API_KEY` or broker keys are absent.
- Do not introduce blocking synchronous `yfinance` calls inside FastAPI async event loops without bounded concurrency (`asyncio.Semaphore`) and SQLite/in-memory caching.
- Do not silently fake live prices when market data fails—always surface data freshness (`delayed` / timestamp / fallback status) clearly in the UI.

---

## 3. Constraints

- **Budget:** ₹0 / \$0 ongoing cost. Rely exclusively on `yfinance` (free, delayed ~15m for NSE) plus an optional zero-cost NSE public quote helper (with automatic fallback to `yfinance` if blocked/rate-limited), local LightGBM, local SQLite (`stock_intelligence.db`), and optional Groq free-tier API.
- **Runtime:** Local Windows environment (`apps/backend` on FastAPI port 8000, `apps/frontend` on Next.js port 3000).
- **Compatibility:** Preserve existing API contracts where possible (additive fields on existing endpoints so existing UI/tests don't break).

---

## 4. Approaches Considered

| Approach | Summary | Trade-offs | Decision |
|---|---|---|---|
| **A. Phased Core-First Upgrade on Current Stack** | Keep FastAPI + SQLite + `yfinance` + Next.js + `lightweight-charts`. Fix data/screener/portfolio accuracy first, then add chart overlays, execution UX, and backtest/journal analytics. | Stays 100% free with zero API keys; intraday bars remain ~1–15m delayed. | **Picked** — best balance of reliability, zero cost, and immediate daily utility. |
| **B. Free-Broker Live Streaming Overhaul** | Integrate a free broker WebSocket (e.g., Angel One SmartAPI or Shoonya) for live ticks. | True live ticks, but requires user broker account, API keys, and daily TOTP login—breaks zero-config usage. | Rejected for core plan (can be an optional future plugin). |
| **C. Multi-Pane Terminal Redesign First** | Rebuild frontend into a TradingView-style multi-pane workspace before fixing backend engines. | Visual overhaul upfront, but leaves 10-stock screener, static portfolio P&L, and 8-symbol AI limit broken underneath. | Rejected — polish should sit on accurate data. |

---

## 5. Architecture & Phased Design

### Phase 1: Data, Screener & Portfolio Accuracy (Backend Core)

1. **Bounded-Concurrency Market Data & Caching (`apps/backend/app/modules/market_data/service.py`, `yfinance_provider.py`)**
   - Add an in-memory TTL cache for quotes (e.g., 60s for intraday/quotes, 15m for daily candles) on top of existing SQLite candle persistence so repeated UI switches or screener runs don't hammer Yahoo Finance.
   - Add a `Semaphore(5)` around concurrent `yfinance` fetches in batch operations.
   - Keep `YFinanceProvider` as primary zero-cost source; normalize NSE/BSE symbols consistently across all services.

2. **Full-Universe Parallel Screener (`apps/backend/app/modules/screener/service.py`, `api/v1/screener.py`)**
   - Scan all 50 instruments from `get_instruments()` concurrently (bounded by semaphore) instead of `[:10]`.
   - Support `strategy` parameter:
     - `"swing_momentum"` (`1d` candles, `MTMStrategyService.evaluate`)
     - `"intraday_orb"` (`5m` candles, `IntradayPlaybook.evaluate`)
   - Add optional filter parameters in `ScreenerRequest`: `sectors: Optional[List[str]]`, `signal_filter: Optional[str]`, `min_setup_score: float`.
   - Return `sector`, `rsi_14`, `volume_ratio`, and `timeframe` per candidate so the frontend can filter and sort cleanly.

3. **Mark-to-Market Paper Portfolio (`apps/backend/app/modules/paper_trading/service.py`, `api/v1/paper.py`)**
   - When returning portfolio positions (`GET /api/v1/paper/portfolio`), enrich each open position with `current_price` (latest quote/candle close), `market_value`, `unrealized_pnl`, and `unrealized_pnl_pct`.
   - Update `PaperOrder` sell/square-off logic so market/auto square-off uses the latest fetched LTP when `limit_price` is omitted (instead of `average_price * 1.02` on the frontend).
   - Add a `GET /api/v1/paper/journal` (or include closed-trade stats in portfolio response) summarizing realized P&L, win rate, and trade history.

4. **Dynamic Symbol Resolution in AI Analyst (`apps/backend/app/modules/research_agent/analyst.py`)**
   - Replace the hardcoded 8-symbol list with dynamic matching against `YFinanceProvider.get_instruments()` (matching both symbol and company name tokens) plus regex fallback for uppercase NSE tickers explicitly written in the query.
   - Support intraday vs. swing context when the user asks about intraday setups.

---

### Phase 2: Chart Overlays & Execution UX (Frontend + Technical Endpoint)

1. **Technical Overlay Series API (`apps/backend/app/api/v1/market.py` or `recommendations.py`)**
   - Return aligned indicator series (or include in candle/analysis response): `ema_20`, `ema_50`, `ema_200` (when available), and session `vwap` (for intraday timeframes) keyed by timestamp so `TradingViewChart` can plot them without duplicating indicator math in TypeScript.

2. **Interactive Chart Overlays (`apps/frontend/components/TradingViewChart.tsx`)**
   - Add `LineSeries` overlays for EMA 20 (cyan), EMA 50 (amber), EMA 200 (violet), and VWAP (pink dashed, intraday).
   - Add `createPriceLine` markers for the active recommendation's **Entry Zone** (dashed green), **Stop-Loss** (solid rose), and **Target 1 / Target 2** (emerald).
   - Add compact pill toggles in the chart header (`EMA 20/50/200`, `VWAP`, `Trade Levels`) so the user can declutter at a glance.

3. **Screener & Analysis Flow (`apps/frontend/components/ScreenerView.tsx`, `StockAnalysisView.tsx`)**
   - Add **Swing (`1d`) / Intraday (`5m`)** strategy toggle, **Sector** filter dropdown, and **Min Score** slider in `ScreenerView`.
   - Clicking any row in `ScreenerView` navigates to `StockAnalysisView` with both the selected `symbol` and the active `mode` (`swing` / `intraday`) preserved.
   - In `StockAnalysisView`, keep the Zerodha CNC/MIS + GTT execution card concise with one-click copy buttons for Entry, Stop-Loss, Target, and Quantity, and reconcile capital required vs. risk per share clearly.

---

### Phase 3: Backtest Visualization & Paper Journal (Validation Loop)

1. **Backtest Equity Curve (`apps/backend/app/modules/backtesting/engine.py`, `apps/frontend/components/BacktestView.tsx`)**
   - Include `equity_curve: List[{date, equity}]` in `BacktestMetrics` (the backend already computes `equity_curve` internally).
   - Render an area/line equity curve chart using `lightweight-charts` above the trade log in `BacktestView`, plus win/loss distribution badges.

2. **Paper Portfolio Mark-to-Market & Journal (`apps/frontend/components/PaperPortfolioView.tsx`)**
   - Display Total Equity using `current_cash + sum(market_value)`, showing **Unrealized P&L** and **Realized P&L** separately.
   - Add a **Square Off @ LTP** action that fetches/uses current market price.
   - Add a **Trade Journal** section below open positions showing closed trades, win rate, and average R-multiple.

---

## 6. What's Left to the Builder

- Exact Tailwind styling, spacing, and responsive breakpoints (consistent with existing `#0b0f19` / `#05070d` dark terminal palette).
- Exact TTL durations and semaphore concurrency limits tuned if Yahoo Finance throttles during testing.
- Unit/integration test cases in `apps/backend/tests/` for parallel screener, mark-to-market portfolio math, and backtest equity curve serialization, plus `npx tsc --noEmit` and `npm run build` verification on `apps/frontend`.
