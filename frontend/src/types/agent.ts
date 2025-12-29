export interface AgentState {
  state: string;
  current_strategy: string | null;
  auto_trading: boolean;
  symbols: string[];
  observation_count: number;
  plan_count: number;
  execution_count: number;
}

export interface AgentStrategy {
  name: string;
  description: string;
  active: boolean;
}

export interface AgentCycleResult {
  success: boolean;
  observation?: Record<string, any>;
  plan?: Record<string, any>;
  execution_result?: {
    success: boolean;
    errors?: string[];
    feedback?: Record<string, any>;
  };
  error?: string;
}

export interface MarketKline {
  open_time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  close_time: number;
}

export interface MarketKlinesResponse {
  symbol: string;
  interval: string;
  klines: MarketKline[];
}

export interface AgentHistoryItem {
  symbol: string;
  timestamp: number;
  price: number;
  price_change: number;
  confidence: number;
  actions_count: number;
  success: boolean;
  errors_count: number;
}

export interface KlineData {
  symbol: string;
  klines: MarketKline[];
}

export interface IndicatorData {
  symbol: string;
  klines: MarketKline[];
  indicators: {
    rsi?: number[];
    macd?: number[];
    ma?: number[];
    boll?: {
      upper: number[];
      middle: number[];
      lower: number[];
    };
    kdj?: {
      k: number[];
      d: number[];
      j: number[];
    };
  };
}

export interface ExecutionHistoryItem {
  symbol: string;
  timestamp: string;
  success: boolean;
  confidence: number;
  error?: string;
}

// 市场分析相关类型
export interface MarketStatus {
  trend: string;
  strength: string;
  volatility: string;
  momentum: string;
}

export interface TechnicalIndicators {
  MA5?: number;
  MA10?: number;
  MA20?: number;
  MA50?: number;
  RSI?: number;
  MACD?: number;
  MACD_signal?: number;
  MACD_histogram?: number;
  BB_upper?: number;
  BB_middle?: number;
  BB_lower?: number;
  momentum?: number;
  volatility?: number;
}

export interface PriceAction {
  recent_high?: number;
  recent_low?: number;
  price_change_1d?: number;
  price_change_5d?: number;
  current_close?: number;
  daily_change_pct?: number;
  high_24h?: number;
  low_24h?: number;
}

export interface VolumeAnalysis {
  avg_volume: number;
  current_volume: number;
  volume_trend: string;
}

export interface TrendAnalysis {
  primary_trend: string;
  intermediate_trend: string;
  short_trend: string;
  trend_strength: number;
}

export interface RiskMetrics {
  sharpe_ratio: number;
  max_drawdown: number;
  volatility: number;
  var_95: number;
}

export interface DataQuality {
  available_periods: number;
  indicators_calculated: boolean;
  timestamp_current: string;
  warning?: string;
}

export interface MarketAnalysis {
  timestamp: string;
  symbol: string;
  current_price: number;
  market_status: MarketStatus;
  technical_indicators: Record<string, number>;
  price_action: Record<string, any>;
  volume_analysis: Record<string, any>;
  trend_analysis: Record<string, any>;
  risk_metrics: Record<string, any>;
  data_quality: Record<string, any>;
  position?: {
    quantity: number;
    avg_price: number;
    current_pnl: number;
    pnl_percentage: number;
    status: string;
  };
}

export interface MarketAnalysisResponse {
  symbol: string;
  analysis: MarketAnalysis;
  data_points: number;
  indicators_calculated: number;
  timestamp: string;
}

export interface TechnicalIndicatorsResponse {
  symbol: string;
  indicators: TechnicalIndicators;
  available_indicators: string[];
  data_points_used: number;
}

export interface ChartDataPoint {
  timestamp: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface ChartDataResponse {
  symbol: string;
  data: ChartDataPoint[];
  count: number;
}


