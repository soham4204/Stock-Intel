const rawEnvUrl = process.env.NEXT_PUBLIC_API_URL?.trim().replace(/\/$/, "");
const API_BASE_URL =
  rawEnvUrl && /^https?:\/\//i.test(rawEnvUrl)
    ? rawEnvUrl
    : (typeof window !== "undefined" ? "/api/proxy" : "http://127.0.0.1:8000/api/v1");

export interface Candle {
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface StatutoryChargesBreakdown {
  brokerage: number;
  stt: number;
  exchange_charges: number;
  stamp_duty: number;
  sebi_charges: number;
  gst: number;
  dp_charges: number;
  total_charges: number;
  net_pnl_at_target_1: number;
  net_pnl_at_target_2: number;
  net_pnl_at_stop_loss: number;
}

export interface GTTOCOOrderPlan {
  name: string;
  quantity: number;
  trigger_price_sl: number;
  limit_price_sl: number;
  trigger_price_target: number;
  limit_price_target: number;
}

export interface BrokerOrderTicket {
  exchange: string;
  product: string;
  order_type: string;
  limit_price: number;
  quantity: number;
  entry_range: string;
}

export interface RecommendationResponse {
  id: string;
  symbol: string;
  signal: string;
  setup_score: number;
  quality_score: number;
  confidence: number;
  horizon_days: number;
  price_levels: {
    current_price: number;
    entry: { low: number; high: number };
    stop_loss: number;
    targets: number[];
    risk_reward: number;
  };
  risk_management: {
    allowed: boolean;
    portfolio_equity?: number;
    max_risk_budget?: number;
    risk_fraction_pct?: number;
    risk_per_share?: number;
    suggested_quantity: number;
    capital_required: number;
    risk_amount: number;
    reward_to_risk_ratio?: number;
    rejection_reason?: string;
    statutory_charges?: StatutoryChargesBreakdown;
    gtt_oco_plans?: GTTOCOOrderPlan[];
    broker_order_ticket?: BrokerOrderTicket;
  };
  technical_evidence: {
    ema_20: number;
    ema_50: number;
    ema_200?: number;
    rsi_14: number;
    adx_14: number;
    atr_14: number;
    macd: number;
    volume_ratio: number;
  };
  reasons: string[];
  generated_at: string;
  expires_at: string;
}

export interface FundamentalMetrics {
  symbol: string;
  pe_ratio?: number;
  pb_ratio?: number;
  debt_to_equity?: number;
  roe?: number;
  roce?: number;
  profit_margin_pct?: number;
  revenue_growth_pct?: number;
  dividend_yield_pct?: number;
  quality_score: number;
  quality_rating: string;
  summary_reasons: string[];
}

export interface MLRankingPrediction {
  symbol: string;
  ml_score: number;
  win_probability: number;
  expected_return_10d: number;
  key_drivers: string[];
  model_version?: string;
  oos_ic?: number | null;
  oos_auc?: number | null;
  oos_top_decile_precision?: number | null;
  note?: string | null;
}

export interface MarketRegimeResult {
  regime: string;
  confidence: number;
  volatility_score: number;
  trend_score: number;
  recommendation: string;
}

export interface ResearchResponse {
  query: string;
  timestamp: string;
  summary: string;
  market_regime: string;
  evidence_points: string[];
  candidate_shortlist: Array<{
    symbol: string;
    price?: number;
    signal?: string;
    setup_score?: number;
    quality_score?: number;
    entry?: string;
    stop_loss?: string;
    target?: string;
    pe_ratio?: number;
    debt_to_equity?: number;
  }>;
  risk_assessment: string;
  narrator?: string;
  grounded?: string;
  model_version?: string | null;
}

export interface ScreenerCandidate {
  symbol: string;
  sector?: string;
  cap_tier?: string;
  timeframe?: string;
  close: number;
  signal: string;
  setup_score: number;
  quality_score: number;
  technical_indicators: Record<string, number>;
  proposal: {
    entry: { low: number; high: number };
    stop_loss: number;
    targets: number[];
    risk_reward: number;
    suggested_quantity: number;
    capital_required: number;
  };
  reasons: string[];
  confidence: number;
}

export interface ScreenerResponse {
  status: string;
  as_of: string;
  strategy: string;
  total_scanned: number;
  candidates_count: number;
  candidates: ScreenerCandidate[];
}

export interface PortfolioResponse {
  portfolio_id: string;
  name: string;
  balances: {
    initial_cash: number;
    current_cash: number;
  };
  positions: Array<{
    id: string;
    symbol: string;
    quantity: number;
    average_price: number;
    current_price?: number;
    market_value?: number;
    unrealized_pnl?: number;
    unrealized_pnl_pct?: number;
    price_status?: string;
    stop_loss?: number;
    target_price?: number;
    style?: string;
  }>;
}

export interface PaperJournalResponse {
  total_closed: number;
  win_rate_pct: number;
  realized_pnl: number;
  closed_trades: Array<{
    symbol: string;
    quantity: number;
    entry_price: number;
    exit_price: number;
    net_pnl: number;
    pnl_pct: number;
    fees: number;
    closed_at: string;
  }>;
}

export interface ChartOverlayPoint {
  timestamp: string;
  value: number;
}

export interface ChartOverlays {
  ema_20: ChartOverlayPoint[];
  ema_50: ChartOverlayPoint[];
  ema_200: ChartOverlayPoint[];
  vwap: ChartOverlayPoint[];
}

export interface BacktestMetrics {
  symbol: string;
  start_date: string;
  end_date: string;
  initial_capital: number;
  final_equity: number;
  net_return_pct: number;
  total_trades: number;
  winning_trades: number;
  losing_trades: number;
  win_rate_pct: number;
  profit_factor: number;
  max_drawdown_pct: number;
  sharpe_ratio: number;
  avg_holding_days: number;
  trades: Array<{
    entry_date: string;
    exit_date: string;
    entry_price: number;
    exit_price: number;
    shares: number;
    pnl: number;
    pnl_pct: number;
    exit_reason: string;
    holding_days: number;
  }>;
  equity_curve?: Array<{
    date: string;
    equity: number;
  }>;
}

export interface MarketIndexData {
  name: string;
  symbol: string;
  price: number;
  change: number;
  change_percent: number;
}

export interface InstrumentSummary {
  symbol: string;
  company_name?: string;
  sector?: string;
  cap_tier?: string;
}

export const api = {
  async getInstruments(): Promise<InstrumentSummary[]> {
    const res = await fetch(`${API_BASE_URL}/instruments/list`);
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },
  async getMarketIndices(): Promise<MarketIndexData[]> {
    const res = await fetch(`${API_BASE_URL}/market/indices`);
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },
  async getCandles(symbol: string, timeframe: string = "1d", period: string = "1y"): Promise<Candle[]> {
    const res = await fetch(`${API_BASE_URL}/market/candles/${symbol}?timeframe=${timeframe}&period=${period}`);
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  async getChartOverlays(symbol: string, timeframe: string = "1d", period: string = "1y"): Promise<ChartOverlays> {
    const res = await fetch(`${API_BASE_URL}/market/overlays/${symbol}?timeframe=${timeframe}&period=${period}`);
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  async analyzeStock(symbol: string, mode: "swing" | "intraday" = "swing", timeframe?: string): Promise<RecommendationResponse> {
    const tfParam = timeframe ? `&timeframe=${timeframe}` : "";
    const res = await fetch(`${API_BASE_URL}/recommendations/analyze/${symbol}?mode=${mode}${tfParam}`);
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  async getFundamentals(symbol: string): Promise<FundamentalMetrics> {
    const res = await fetch(`${API_BASE_URL}/analysis/${symbol}/fundamental`);
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  async getMLRank(symbol: string): Promise<MLRankingPrediction> {
    const res = await fetch(`${API_BASE_URL}/ml/rank/${symbol}`);
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  async getMarketRegime(): Promise<MarketRegimeResult> {
    const res = await fetch(`${API_BASE_URL}/ml/regime`);
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  async askResearchAgent(query: string, symbol?: string): Promise<ResearchResponse> {
    const res = await fetch(`${API_BASE_URL}/research/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, symbol })
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  async runScreener(params?: {
    strategy?: "swing_momentum" | "intraday_orb";
    min_setup_score?: number;
    sectors?: string[];
    signal_filter?: string;
    cap_tier?: "LARGE" | "MID" | "SMALL" | "ALL";
  }): Promise<ScreenerResponse> {
    const res = await fetch(`${API_BASE_URL}/screener/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        strategy: params?.strategy ?? "swing_momentum",
        min_setup_score: params?.min_setup_score ?? 60.0,
        sectors: params?.sectors && params.sectors.length > 0 ? params.sectors : undefined,
        signal_filter: params?.signal_filter && params.signal_filter !== "ALL" ? params.signal_filter : undefined,
        cap_tier: params?.cap_tier ?? "LARGE",
      })
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  async getPortfolio(): Promise<PortfolioResponse> {
    const res = await fetch(`${API_BASE_URL}/paper/portfolio`);
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  async getPaperJournal(): Promise<PaperJournalResponse> {
    const res = await fetch(`${API_BASE_URL}/paper/journal`);
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  async submitPaperOrder(order: {
    portfolio_id: string;
    symbol: string;
    side: "BUY" | "SELL";
    quantity: number;
    limit_price?: number;
    stop_loss?: number;
    target_price?: number;
    recommendation_id?: string;
    style?: "swing" | "intraday";
  }) {
    const res = await fetch(`${API_BASE_URL}/paper/orders`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(order)
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  async runBacktest(symbol: string, period: string = "2y"): Promise<BacktestMetrics> {
    const res = await fetch(`${API_BASE_URL}/backtests/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ symbol, period })
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }
};
