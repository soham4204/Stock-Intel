# Stock Intelligence Platform — Complete Product & Technical Architecture

> **Audience:** Human engineers, product owners, and AI coding agents.  
> **Scope:** Indian NSE/BSE equity research, swing & intraday decision support, backtesting, and simulated paper trading — engineered for **₹0 / \$0 ongoing cost**.

---

## 1. Non-Technical Product Overview

### What It Does
**StockIntel** is a personal Indian stock market terminal that turns raw NSE/BSE price data into structured, risk-managed trade plans without requiring paid data feeds or broker API subscriptions.

### Core User Workflows
1. **Daily Best Trade Finder & Screener (`ScreenerView`)**
   - Scans **100 curated NSE equities** across three cap tiers: **Large Cap (Nifty 50)**, **Midcap (25)**, and **Smallcap (25)**.
   - Supports two trading styles: **Swing (`1D`)** and **Intraday (`5m`)**.
   - Surfaces the **Top 3 Highest-Conviction Setups** immediately at the top with 1-click presets (*Daily Best*, *Large Cap Swing*, *Midcap Breakouts*, *Smallcap Momentum*, *Intraday Movers*).
2. **Deep-Dive Stock Analysis & Execution Prep (`StockAnalysisView` + `TradingViewChart`)**
   - Shows **At-a-Glance Verdict Gauges** (Technical Setup `0–100`, Fundamental Quality `0–100`, ML 10-Day Win Probability `%`) and a proportional **Risk/Reward Price Ladder** (`SL ── Entry ── T1 ── T2`).
   - Plots candlesticks, volume, **EMA 20 / 50 / 200**, intraday **VWAP**, and **Entry / Stop-Loss / Target** lines directly on the chart with hover OHLC readouts.
   - Computes exact **position sizing** (default `0.5%` portfolio risk per trade), **Zerodha CNC statutory charges** (STT, exchange, stamp duty, SEBI, GST, DP), and copy-ready **GTT OCO** levels for manual execution on Zerodha Kite.
3. **Simulated Paper Trading & Trade Journal (`PaperPortfolioView`)**
   - Tracks virtual cash (default ₹1,00,000), open positions marked-to-market against latest prices, **Square Off @ LTP**, and a **Paper Trade Journal** showing realized P&L (net of 0.03% estimated charges) and win rate.
4. **Strategy Backtesting (`BacktestView`)**
   - Simulates historical swing trades with next-open execution lag, `0.10%` slippage, `0.03%` brokerage, `2.0x ATR` stop-loss, and `20`-day max holding period.
   - Displays Net Return, Win Rate, Profit Factor, Max Drawdown, Sharpe Ratio, an interactive **Equity Curve**, and a full trade log.
5. **AI Quantitative Research Copilot (`AIAnalystView`)**
   - Conversational multi-turn interface with a 100-stock **Symbol Picker** and 1-click **Quick Ask** prompts.
   - Grounds all numbers in the backend quantitative engines; optionally uses Groq (`GROQ_API_KEY`) to narrate facts into a concise summary (or falls back deterministically to a template with zero external LLM cost).

### Cost & Data Constraints
- **100% Free:** Uses `yfinance` (Yahoo Finance `.NS` / `.BO`), local SQLite or free-tier Neon Postgres, local LightGBM models, and optional Groq free tier.
- **Data Delay:** `yfinance` NSE intraday data is delayed (~15 minutes) and capped by Yahoo window limits (`1m` → `5d`, `5m/15m/30m` → `60d`, `1h` → `60d/730d`).
- **Disclaimer:** Decision support & simulated paper trading only; not financial advice. No automated live broker order execution.

---

## 2. System Architecture

```mermaid
flowchart LR
    UI["Next.js 16 Frontend<br/>(Tailwind v4 + lightweight-charts)"]
    API["FastAPI Backend<br/>(/api/v1/*)"]
    CACHE["In-Memory TTL Cache<br/>(60s quotes/intraday, 15m daily)<br/>+ asyncio.Semaphore(5)"]
    YF["YFinanceProvider<br/>(100 NSE Stocks + Indices)"]
    ENG["Quant Engines<br/>(Technical, MTM-01, Intraday,<br/>Risk, Backtest, LightGBM, AI)"]
    DB["SQLAlchemy Async<br/>(SQLite or Neon Postgres)"]
    GROQ["Optional Groq API<br/>(Narrator Only)"]

    UI <-->|"HTTP JSON / Next Proxy"| API
    API --> ENG
    ENG --> CACHE
    CACHE --> YF
    API <--> DB
    ENG -.->|"Optional narration"| GROQ
```

### Tech Stack
- **Frontend (`apps/frontend`):** Next.js `16.4.4`, React `19.3`, TypeScript `5`, Tailwind CSS `4`, `lightweight-charts` `5.2.1`, `lucide-react`.
- **Backend (`apps/backend`):** Python `3.11+`, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy `2.0` (Async with `aiosqlite` / `asyncpg`), `yfinance`, `numpy`, `pandas`, `polars`, `lightgbm`, `httpx`, `apscheduler`.

---

## 3. Backend Module Map (`apps/backend/app`)

| Layer / Module | Key Files | Responsibility |
|---|---|---|
| **App Entry & Config** | [main.py](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/backend/app/main.py), [config.py](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/backend/app/config.py), [database.py](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/backend/app/core/database.py) | FastAPI lifespan (`init_db`, `init_scheduler`), CORS (`localhost:3000`), `Settings` (`.env`), SQLite/Neon Postgres pool (`pool_size=8, max_overflow=7, pool_recycle=240`). |
| **Market Data Provider** | [base.py](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/backend/app/integrations/brokers/base.py), [yfinance_provider.py](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/backend/app/integrations/brokers/yfinance_provider.py), [service.py](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/backend/app/modules/market_data/service.py) | `YFinanceProvider` (50 Large + 25 Mid + 25 Small NSE stocks, index normalization `^NSEI`/`^NSEBANK`/`^INDIAVIX`/`^BSESN`, interval clamping). `MarketDataService` adds TTL caches (`_quote_cache`, `_candle_cache`), `Semaphore(5)`, and DB persistence. |
| **Technical & Strategy** | `modules/technical/calculations.py`, `indicators.py`, [service.py](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/backend/app/modules/recommendations/service.py), [intraday.py](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/backend/app/modules/recommendations/intraday.py) | `MTMStrategyService` (0–100 swing scoring on EMA 50/200, RSI 14, MACD, ADX, volume); `IntradayPlaybook` (0–100 5m scoring on session VWAP, Opening Range, 9/21 EMA, relative volume). |
| **Risk & Charges** | [position_sizing.py](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/backend/app/modules/risk/position_sizing.py) | Fixed-fractional sizing (`0.5%` risk budget), Zerodha CNC statutory charge breakdown, and GTT OCO order plans. |
| **Screener** | [service.py](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/backend/app/modules/screener/service.py) | Concurrent `asyncio.gather` universe scan using `fetch_candles_cached` (zero DB pool usage), filtering by `cap_tier`, `strategy`, `sectors`, `signal_filter`, `min_setup_score`. |
| **Paper Trading** | [service.py](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/backend/app/modules/paper_trading/service.py), `models.py`, `broker.py` | Cash-reconciled simulated orders, mark-to-market `get_positions` (with `stale` fallback), LTP square-off, and `get_trade_journal` (weighted-average matching net of `0.03%` fees). |
| **Backtesting** | [engine.py](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/backend/app/modules/backtesting/engine.py) | Event-driven daily simulator with next-open fills, slippage, brokerage, ATR stop-loss, and `equity_curve` serialization. |
| **ML & Regime** | `modules/ml/ranker.py`, `regime_classifier.py`, `feature_pipeline.py`, `review.py` | Pretrained LightGBM artifacts (`lgbm_return.txt`, `lgbm_win.txt`) for 10-day win probability/expected return, benchmark regime (`^NSEI`), and prediction tracking. |
| **AI Research Agent** | [analyst.py](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/backend/app/modules/research_agent/analyst.py), [narrator.py](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/backend/app/modules/research_agent/narrator.py) | Dynamic symbol/company matching across all 100 instruments, multi-tool evidence assembly, and grounded Groq narration with deterministic template fallback. |

---

## 4. REST API Endpoints (`/api/v1`)

| Router | Key Endpoints |
|---|---|
| `market` | `GET /market/indices`, `GET /market/quote/{symbol}`, `GET /market/candles/{symbol}`, `GET /market/overlays/{symbol}` |
| `instruments` | `GET /instruments/list` (fast zero-DB 100-stock list), `GET /instruments` |
| `recommendations` | `GET /recommendations/analyze/{symbol}?mode=swing\|intraday&timeframe=...` |
| `screener` | `POST /screener/run` (`strategy`, `cap_tier`, `min_setup_score`, `sectors`, `signal_filter`) |
| `paper` | `GET /paper/portfolio`, `GET /paper/journal`, `POST /paper/orders` |
| `backtests` | `POST /backtests/run` |
| `fundamentals` | `GET /analysis/{symbol}/fundamental` |
| `ml` | `GET /ml/regime`, `GET /ml/rank/{symbol}`, `GET /ml/review` |
| `research` | `POST /research/ask` |

---

## 5. Frontend Architecture (`apps/frontend`)

- **Entry & Routing:** Single-page 5-tab workspace in [page.tsx](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/frontend/app/page.tsx) + sticky index ticker & nav in [Header.tsx](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/frontend/components/Header.tsx).
- **API Client:** Typed fetch wrapper in [api.ts](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/frontend/lib/api.ts) (`NEXT_PUBLIC_API_URL` or `/api/proxy` rewrite in [next.config.ts](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/frontend/next.config.ts)).
- **Views:**
  - [StockAnalysisView.tsx](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/frontend/components/StockAnalysisView.tsx) + [TradingViewChart.tsx](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/frontend/components/TradingViewChart.tsx)
  - [ScreenerView.tsx](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/frontend/components/ScreenerView.tsx)
  - [BacktestView.tsx](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/frontend/components/BacktestView.tsx)
  - [PaperPortfolioView.tsx](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/frontend/components/PaperPortfolioView.tsx)
  - [AIAnalystView.tsx](file:///c:/Users/psoha/OneDrive/Desktop/stock/apps/frontend/components/AIAnalystView.tsx)

---

## 6. Running & Verification

- **Backend:** `uvicorn app.main:app --reload --port 8000` (from `apps/backend`).
- **Frontend:** `npm run dev` (from `apps/frontend`, port `3000`).
- **Offline Backend Unit Tests:** `python -m pytest tests/test_calculations.py tests/test_backtest_engine.py tests/test_risk_engine.py tests/test_lgbm_ranker.py tests/test_prediction_review.py tests/test_recommendation_pipeline.py -q` (from `apps/backend`).
- **Frontend Checks:** `npx tsc --noEmit && npm run build` (from `apps/frontend`).
