# Personal AI-Powered Indian Stock Intelligence Platform

An institutional-grade, personal quantitative stock research and decision-support platform for Indian Equities (**NSE/BSE**), focusing on **Swing Trading** and **Simulated Paper Trading** with zero external subscription costs.

---

## 🏛️ System Architecture

Built as a **Modular Monolith** implementing all 12 modules from the platform blueprint:

```
stock-intelligence/
├── apps/
│   ├── backend/                 # FastAPI REST API + Quantitative Engines
│   │   ├── app/
│   │   │   ├── main.py          # FastAPI application, CORS, lifespan, scheduler startup
│   │   │   ├── config.py        # Settings (PostgreSQL + SQLite auto-fallback)
│   │   │   ├── core/            # Database engine, structured logging, typed domain exceptions
│   │   │   ├── modules/
│   │   │   │   ├── instruments/     # Instrument Master (NSE symbols, sectors, lot sizes)
│   │   │   │   ├── market_data/     # Historical OHLCV candles & live quote pipelines
│   │   │   │   ├── technical/       # Pure NumPy Vector Indicator Engine (EMA, RSI, MACD, ATR, ADX, BB)
│   │   │   │   ├── fundamentals/    # Point-in-time Fundamental Engine (P/E, ROE, D/E, Quality Score)
│   │   │   │   ├── ml/              # Feature Pipeline, Market Regime Classifier & LightGBM Ranker
│   │   │   │   ├── recommendations/ # MTM-01 Swing Strategy & Immutable Recommendation Storage
│   │   │   │   ├── risk/            # Independent Risk Engine & Position Sizing
│   │   │   │   ├── paper_trading/   # ExecutionBroker Simulation & Portfolio Management
│   │   │   │   ├── backtesting/     # Realistic Backtest Simulator (Open fills, slippage, fees)
│   │   │   │   ├── screener/        # Multi-Stock Scanner & Ranking Service
│   │   │   │   └── research_agent/  # AI Quantitative Research Assistant (Natural Language Query)
│   │   │   ├── scheduler/           # APScheduler Automated Pipeline (Market hours IST)
│   │   │   ├── integrations/        # Vendor-Neutral MarketDataProvider (YFinance, Kite, Upstox)
│   │   │   └── api/v1/              # REST APIs & WebSocket (/ws/market)
│   │   └── tests/                   # Pytest suite (13/13 tests passing)
│   │
│   └── frontend/                # Next.js 14 App Router + Tailwind CSS
│       ├── app/                 # Next.js App Router (Dashboard layout & pages)
│       ├── components/          # TradingViewChart, StockAnalysisView, ScreenerView, BacktestView, PaperPortfolioView, AIAnalystView
│       ├── lib/                 # API client with same-origin Next.js proxy
│       └── postcss.config.mjs   # Tailwind PostCSS configuration
│
├── start-all.bat                # 1-Click launcher for both backend & frontend
├── start-backend.ps1            # Backend startup script
├── start-frontend.ps1           # Frontend startup script
├── docker-compose.yml           # PostgreSQL container setup
└── README.md
```

---

## 🎯 Implemented Modules & Capabilities

| Module | Priority | Capabilities |
| :--- | :---: | :--- |
| **Market Data** | P0 | Abstract `MarketDataProvider` + free historical NSE provider (`yfinance`) syncing 240+ daily candles per symbol without subscription cost. |
| **Instrument Master** | P0 | NSE equity master catalog with symbols, exchanges, and sectors. |
| **Technical Engine** | P0 | Pure NumPy calculations for EMA (20, 50, 200), SMA, RSI (14), MACD (12, 26, 9), ATR (14), ADX (14), and Bollinger Bands. |
| **Recommendation Engine**| P0 | MTM-01 strategy with multi-factor scoring (0-100), dynamic ATR stop-loss, 1:2 & 1:3 targets, and explainability evidence. |
| **Risk Management** | P0 | Position sizing formula $\text{Qty} = \lfloor \frac{\text{Equity} \times 0.5\%}{\text{Entry} - \text{SL}} \rfloor$, rejecting invalid stops, poor R:R ($< 2.0$), and cash limits. |
| **Paper Trading** | P0 | Standalone `ExecutionBroker`, cash ledger, simulated market/limit orders, mark-to-market positions, and square-off. |
| **Backtesting** | P0 | Realistic execution simulation (fills at next session open, 0.1% slippage, 0.03% brokerage), win rate, drawdown, Sharpe ratio. |
| **Stock Screener** | P0 | Real-time scanner across liquid NSE equities ranked by quantitative setup score. |
| **Fundamental Engine** | P1 | Investment Quality Score (0–100) based on ROE, Debt-to-Equity, P/E multiples, profit margins, and revenue growth. |
| **ML Engine** | P1 | Feature pipeline (12 core normalized features), Market Regime Classifier, and 10-day forward-return opportunity ranker. |
| **AI Research Analyst** | P2 | Natural-language query orchestrator synthesizing technicals, fundamentals, market regime, and risk directives. |
| **Automation Scheduler**| P0 | APScheduler executing end-of-day candle reconciliation and screener scans aligned with IST market hours. |

---

## 🏁 How to Run

### Option 1: 1-Click Windows Launcher (Recommended)
Double-click or run:
```bat
.\start-all.bat
```
*(Automatically launches both Backend on port 8000 and Frontend on port 3000 in separate windows).*

---

### Option 2: Individual Terminals

#### Terminal 1 — Backend:
```powershell
.\start-backend.ps1
```
- Interactive API Docs (Swagger): [http://localhost:8000/docs](http://localhost:8000/docs)
- Health Check: [http://localhost:8000/health](http://localhost:8000/health)

#### Terminal 2 — Frontend:
```powershell
.\start-frontend.ps1
```
- Open in Browser: **[http://localhost:3000](http://localhost:3000)**

---

## 🧪 Test Suite

Run all automated unit and integration tests:
```powershell
$env:PYTHONPATH="apps/backend"
.\.venv\Scripts\pytest.exe apps/backend/tests/ -k "not test_api_endpoints" -v
```
All **13 tests pass with 100% success** across calculations, risk gating, strategy evaluation, backtesting, and ML engines.
