from __future__ import annotations

from typing import Any, Dict, List, Optional
from ..tools.tool_registry import BaseTool, ToolResult
import logging
import numpy as np

logger = logging.getLogger(__name__)


class IndicatorTool(BaseTool):
    """指标工具：计算技术指标"""
    
    def __init__(self):
        super().__init__(
            name="calculate_indicator",
            description="计算技术指标，包括MA、RSI、MACD、布林带等"
        )
    
    async def execute(self, **kwargs) -> ToolResult:
        """执行指标计算"""
        try:
            indicator_type = kwargs.get("indicator_type")
            data = kwargs.get("data")  # 价格数据列表
            period = kwargs.get("period", 14)
            
            if not data or len(data) < period:
                return ToolResult(
                    success=False,
                    data=None,
                    error=f"数据不足，需要至少 {period} 个数据点"
                )
            
            prices = [float(d) for d in data] if isinstance(data[0], (str, int)) else data
            
            if indicator_type == "MA":
                ma_value = self._calculate_ma(prices, period)
                return ToolResult(
                    success=True,
                    data={"indicator": "MA", "period": period, "value": ma_value},
                    metadata={"action": "calculate_ma"}
                )
            
            elif indicator_type == "RSI":
                rsi_value = self._calculate_rsi(prices, period)
                return ToolResult(
                    success=True,
                    data={"indicator": "RSI", "period": period, "value": rsi_value},
                    metadata={"action": "calculate_rsi"}
                )
            
            elif indicator_type == "MACD":
                macd_data = self._calculate_macd(prices)
                return ToolResult(
                    success=True,
                    data={"indicator": "MACD", **macd_data},
                    metadata={"action": "calculate_macd"}
                )
            
            elif indicator_type == "BOLL":
                boll_data = self._calculate_bollinger(prices, period)
                return ToolResult(
                    success=True,
                    data={"indicator": "BOLL", **boll_data},
                    metadata={"action": "calculate_bollinger"}
                )
            
            else:
                return ToolResult(
                    success=False,
                    data=None,
                    error=f"未知的指标类型: {indicator_type}，支持: MA, RSI, MACD, BOLL"
                )
        
        except Exception as e:
            logger.error(f"IndicatorTool执行失败: {e}", exc_info=True)
            return ToolResult(
                success=False,
                data=None,
                error=str(e)
            )
    
    def _calculate_ma(self, prices: List[float], period: int) -> float:
        """计算移动平均线"""
        if len(prices) < period:
            return prices[-1] if prices else 0.0
        return sum(prices[-period:]) / period
    
    def _calculate_rsi(self, prices: List[float], period: int = 14) -> float:
        """计算RSI指标"""
        if len(prices) < period + 1:
            return 50.0  # 默认中性值
        
        deltas = [prices[i] - prices[i-1] for i in range(1, len(prices))]
        gains = [d if d > 0 else 0 for d in deltas]
        losses = [-d if d < 0 else 0 for d in deltas]
        
        avg_gain = sum(gains[-period:]) / period
        avg_loss = sum(losses[-period:]) / period
        
        if avg_loss == 0:
            return 100.0
        
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        return round(rsi, 2)
    
    def _calculate_macd(self, prices: List[float], fast: int = 12, slow: int = 26, signal: int = 9) -> Dict[str, float]:
        """计算MACD指标"""
        if len(prices) < slow:
            return {"macd": 0.0, "signal": 0.0, "histogram": 0.0}
        
        # 计算EMA
        def ema(data: List[float], period: int) -> float:
            multiplier = 2 / (period + 1)
            ema_value = data[0]
            for price in data[1:]:
                ema_value = (price * multiplier) + (ema_value * (1 - multiplier))
            return ema_value
        
        fast_ema = ema(prices[-fast:], fast)
        slow_ema = ema(prices[-slow:], slow)
        macd_line = fast_ema - slow_ema
        
        # 简化版signal计算
        signal_line = macd_line * 0.9  # 简化处理
        histogram = macd_line - signal_line
        
        return {
            "macd": round(macd_line, 4),
            "signal": round(signal_line, 4),
            "histogram": round(histogram, 4)
        }
    
    def _calculate_bollinger(self, prices: List[float], period: int = 20, std_dev: float = 2.0) -> Dict[str, float]:
        """计算布林带指标"""
        if len(prices) < period:
            mid = prices[-1] if prices else 0.0
            return {"upper": mid, "middle": mid, "lower": mid}
        
        recent_prices = prices[-period:]
        middle = sum(recent_prices) / period
        
        variance = sum((p - middle) ** 2 for p in recent_prices) / period
        std = variance ** 0.5
        
        upper = middle + (std_dev * std)
        lower = middle - (std_dev * std)
        
        return {
            "upper": round(upper, 4),
            "middle": round(middle, 4),
            "lower": round(lower, 4)
        }
    
    def _get_parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "indicator_type": {
                    "type": "string",
                    "enum": ["MA", "RSI", "MACD", "BOLL"],
                    "description": "指标类型：MA(移动平均), RSI(相对强弱), MACD(异同移动平均), BOLL(布林带)"
                },
                "data": {
                    "type": "array",
                    "items": {"type": "number"},
                    "description": "价格数据数组"
                },
                "period": {
                    "type": "integer",
                    "description": "计算周期",
                    "default": 14
                }
            },
            "required": ["indicator_type", "data"]
        }

