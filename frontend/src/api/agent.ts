import { apiClient } from "./client";
import type {
  AgentState,
  AgentStrategy,
  AgentCycleResult,
  AgentHistoryItem,
  MarketKlinesResponse
} from "@/types/agent";

export async function getStatus() {
  const { data } = await apiClient.get("/status");
  return data;
}

export async function getAgentState(): Promise<AgentState> {
  const { data } = await apiClient.get("/agent/state");
  return data;
}

export async function listStrategies(): Promise<{ strategies: AgentStrategy[] }> {
  const { data } = await apiClient.get("/agent/strategies");
  return data;
}

export async function activateStrategy(name: string) {
  const { data } = await apiClient.post(`/agent/strategy/${encodeURIComponent(name)}/activate`);
  return data;
}

export async function deactivateStrategy() {
  const { data } = await apiClient.post("/agent/strategy/deactivate");
  return data;
}

export async function setAutoTrading(enabled: boolean) {
  const { data } = await apiClient.post("/agent/auto-trading", null, {
    params: { enabled }
  });
  return data;
}

export async function runCycle(symbol?: string): Promise<AgentCycleResult> {
  const { data } = await apiClient.post("/agent/cycle", { symbol });
  return data;
}

export async function getMarketKlines(params: {
  symbol: string;
  interval?: string;
  limit?: number;
}): Promise<MarketKlinesResponse> {
  const { data } = await apiClient.get("/market/klines", { params });
  return data;
}

export async function getAgentHistory(limit = 20): Promise<{ history: AgentHistoryItem[] }> {
  const { data } = await apiClient.get("/agent/history", { params: { limit } });
  return data;
}

export async function getKlines(symbol: string, interval = "5m", limit = 100) {
  const { data } = await apiClient.get("/market/klines", {
    params: { symbol, interval, limit }
  });
  return data;
}

export async function getIndicators(symbol: string, interval = "5m", limit = 100) {
  const { data } = await apiClient.get("/market/indicators", {
    params: { symbol, interval, limit }
  });
  return data;
}

export async function getExecutionHistory(limit = 10) {
  const { data } = await apiClient.get("/agent/execution-history", {
    params: { limit }
  });
  return data.history || [];
}

// 市场分析相关API
export interface MarketAnalysis {
  symbol: string;
  analysis: {
    timestamp: string;
    symbol: string;
    current_price: number;
    market_status: {
      trend: string;
      strength: string;
      volatility: string;
      momentum: string;
    };
    technical_indicators: Record<string, number>;
    price_action: Record<string, any>;
    volume_analysis: Record<string, any>;
    trend_analysis: Record<string, any>;
    risk_metrics: Record<string, any>;
    data_quality: Record<string, any>;
  };
  data_points: number;
  indicators_calculated: number;
  timestamp: string;
}

export interface TechnicalIndicators {
  symbol: string;
  indicators: Record<string, number>;
  available_indicators: string[];
  data_points_used: number;
}

export async function getMarketAnalysis(symbol: string, periods = 50): Promise<MarketAnalysis> {
  const { data } = await apiClient.get(`/market-analysis/${symbol}`, {
    params: { periods }
  });
  return data;
}

export async function getTechnicalIndicators(symbol: string, periods = 50): Promise<TechnicalIndicators> {
  const { data } = await apiClient.get(`/market-analysis/${symbol}/indicators`, {
    params: { periods }
  });
  return data;
}

export async function getChartData(symbol: string, periods = 100) {
  const { data } = await apiClient.get(`/market-analysis/${symbol}/chart-data`, {
    params: { periods }
  });
  return data;
}


