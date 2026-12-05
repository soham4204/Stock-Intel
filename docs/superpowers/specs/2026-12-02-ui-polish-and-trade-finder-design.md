# UI/UX Simplification & Daily Best Trade Finder — Design Spec

**Date:** 2026-12-02  
**Status:** Draft (Pending User Approval)  
**Scope:** `apps/frontend` (`TradingViewChart.tsx`, `StockAnalysisView.tsx`, `ScreenerView.tsx`, `AIAnalystView.tsx`) + optional lightweight `/api/v1/instruments` list endpoint in `apps/backend` for the AI Analyst symbol picker.

---

## 1. Intent & Why

While the underlying quantitative engines (50/100-stock parallel screener, chart overlays, mark-to-market paper portfolio, and AI analyst) are functional, three screens still feel dense or intimidating to use daily:
- **Visualizations:** `TradingViewChart` lacks a clear color legend and hover OHLC readout, and `StockAnalysisView` presents raw metrics without visual score gauges or a price-level ladder.
- **Screener:** Shows a flat, unsortable table with no 1-click presets or immediate "best trades today" summary.
- **AI Analyst:** Behaves like a single-shot text form rather than a guided chat copilot with auto-run prompts, a symbol picker, and actionable stock cards.

This design applies **Approach 1 (Guided Simplicity & Visual Polish)** and adds a **Daily Best Trade Finder** so a user can go from opening the app to inspecting the top 1–3 trades of the day in one click.

---

## 2. Goals, Non-Goals & Constraints

### Goals
1. **1-Click Daily Best Trade Finder:** Surface the top 3 highest-conviction setups right now (with Swing or Intraday toggle) as clean comparison cards with 1-click **Analyze & Trade**.
2. **Self-Explanatory Visualizations:** Color-coded legend + crosshair OHLC readout on `TradingViewChart`, plus visual **Score Gauges** and a **Risk/Reward Price Ladder** (`SL ── Entry ── T1 ── T2`) in `StockAnalysisView`.
3. **Effortless Screener:** 1-click preset pills, sortable columns, and visual score bars.
4. **Conversational AI Analyst:** Multi-turn chat thread, 1-click auto-run prompt chips, a 100-stock symbol picker, and visual Stock Action Cards with **Open Chart**.
5. **100% Free:** Zero paid APIs or external UI libraries; built purely with existing Tailwind v4, `lucide-react`, and `lightweight-charts`.

### Non-Goals
- Merging all views into a single crowded 3-pane terminal (rejected Approach 2).
- Replacing open-ended AI/screener controls with a rigid wizard (rejected Approach 3).

---

## 3. Detailed UI/UX Design

### A. Daily Best Trade Finder (`ScreenerView.tsx`)
- Placed as a highlighted hero strip at the top of `ScreenerView` (with a **Find Today's Best Trades** button + Swing/Intraday toggle).
- Automatically highlights the **Top 3 Setups** (ranked by `setup_score`, filtered to `BUY` / `WATCH` with valid R:R) in 3 side-by-side cards showing:
  - Symbol, Sector, Cap Tier badge (`LARGE` / `MID` / `SMALL`), and Signal badge.
  - Setup Score bar (`0–100`) and R:R ratio (`1:2.0` / `1:1.5`).
  - Entry Range, Stop-Loss, Target 1, and Suggested Qty (for ₹1,00,000 capital).
  - Primary CTA: **Open Chart & Execute →** (navigates directly to `StockAnalysisView` in the matching `swing`/`intraday` mode).

### B. Visualizations (`TradingViewChart.tsx` & `StockAnalysisView.tsx`)
- **`TradingViewChart.tsx`:**
  - Add a compact **Color Legend** row below the header (`Cyan: EMA 20`, `Amber: EMA 50`, `Violet: EMA 200`, `Pink: VWAP`, `Green/Red: Entry/SL/Targets`) reflecting only currently enabled overlays.
  - Subscribe to `chart.subscribeCrosshairMove` to display live hovered bar `O / H / L / C` and volume in the header (falling back to latest candle when not hovering).
- **`StockAnalysisView.tsx`:**
  - Add an **At-a-Glance Verdict Strip** above the chart/details with 3 visual progress gauges: **Technical Setup (0–100)**, **Fundamental Quality (0–100)**, and **ML 10d Win Prob (%)**.
  - Add a horizontal **Risk/Reward Price Ladder** bar plotting `Stop-Loss`, `Entry`, `Target 1`, and `Target 2` proportionally with `% upside` and `% risk` labels.

### C. Screener (`ScreenerView.tsx`)
- Add **1-Click Preset Pills**:
  - `Daily Best (All Caps)` (All caps, min score 65, BUY)
  - `Large Cap Swing` (Large cap, Swing 1D, min score 60)
  - `Midcap Breakouts` (Midcap, Swing 1D, min score 60)
  - `Smallcap Momentum` (Smallcap, Swing 1D, min score 60)
  - `Intraday Movers` (Large cap, Intraday 5m, min score 55)
- Make table headers clickable to sort by `Setup Score`, `Price`, `RSI`, or `R:R`, and render a visual mini score bar in each row.

### D. AI Analyst (`AIAnalystView.tsx` + `apps/backend/app/api/v1/instruments.py`)
- Add `GET /api/v1/instruments/list` (or reuse existing instruments endpoint if present) returning the 100 instruments (`symbol`, `company_name`, `sector`, `cap_tier`) for a searchable **Symbol Picker** dropdown next to the chat input.
- Convert `AIAnalystView` into a **multi-turn conversation thread** (user bubbles + AI analyst cards) with a **Clear Chat** button.
- Clicking any **Suggested Prompt Chip** immediately submits that query instead of only filling the text box.
- Render `candidate_shortlist` items as clean **Stock Action Cards** with Score, Entry/SL/Target, and a 1-click **Open Chart →** button.
