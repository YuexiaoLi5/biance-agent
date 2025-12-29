from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Dict


@dataclass
class AnomalySignal:
    symbol: str
    type: str  # price_spike | volume_spike | top_gainers | top_losers
    strength: float
    meta: Dict[str, Any]


class AnomalyDetector:
    def detect_price_spike(self, closes: List[float], threshold_sigma: float = 3.0) -> float:
        """检测价格异动"""
        if len(closes) < 2:
            return 0.0
        
        # 计算收益率
        returns = []
        for i in range(1, len(closes)):
            if closes[i-1] != 0:
                returns.append((closes[i] - closes[i-1]) / closes[i-1])
        
        if not returns:
            return 0.0
            
        # 计算 Z-score
        mean_return = sum(returns) / len(returns)
        variance = sum((r - mean_return) ** 2 for r in returns) / len(returns)
        std_return = variance ** 0.5 if variance > 0 else 1e-9
        
        latest_return = returns[-1]
        z_score = (latest_return - mean_return) / std_return
        return float(z_score)

    def detect_volume_spike(self, volumes: List[float], threshold_sigma: float = 3.0) -> float:
        """检测成交量异动"""
        if len(volumes) < 2:
            return 0.0
            
        # 计算 Z-score
        mean_vol = sum(volumes[:-1]) / (len(volumes) - 1)
        variance = sum((v - mean_vol) ** 2 for v in volumes[:-1]) / (len(volumes) - 1)
        std_vol = variance ** 0.5 if variance > 0 else 1e-9
        
        latest_vol = volumes[-1]
        z_score = (latest_vol - mean_vol) / std_vol
        return float(z_score)

    def build_top_movers(self, tickers: List[Dict[str, Any]], top_n: int = 10) -> Dict[str, List[Dict[str, Any]]]:
        """构建涨跌榜"""
        if not tickers:
            return {"gainers": [], "losers": []}
            
        # 过滤有效数据
        valid_tickers = []
        for ticker in tickers:
            if "priceChangePercent" in ticker:
                try:
                    change_pct = float(ticker["priceChangePercent"])
                    valid_tickers.append((ticker, change_pct))
                except (ValueError, TypeError):
                    continue
        
        # 排序
        valid_tickers.sort(key=lambda x: x[1], reverse=True)
        gainers = [t[0] for t in valid_tickers[:top_n]]
        
        valid_tickers.sort(key=lambda x: x[1])
        losers = [t[0] for t in valid_tickers[:top_n]]
        
        return {
            "gainers": gainers,
            "losers": losers,
        }


