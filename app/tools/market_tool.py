from __future__ import annotations

from typing import Any, Dict, List, Optional
from ..tools.tool_registry import BaseTool, ToolResult
from ..market.watcher import MarketWatcher
import logging

logger = logging.getLogger(__name__)


class MarketTool(BaseTool):
    """行情工具：获取市场数据"""
    
    def __init__(self, market_watcher: Optional[MarketWatcher] = None):
        super().__init__(
            name="get_market_data",
            description="获取市场行情数据，包括K线、价格、成交量等"
        )
        self.market_watcher = market_watcher or MarketWatcher()
    
    async def execute(self, **kwargs) -> ToolResult:
        """执行行情查询"""
        try:
            action = kwargs.get("action", "price")
            symbol = kwargs.get("symbol", "BTCUSDT")
            
            if action == "price":
                price = self.market_watcher.get_ticker_price(symbol)
                return ToolResult(
                    success=True,
                    data={"symbol": symbol, "price": price},
                    metadata={"action": "get_price"}
                )
            
            elif action == "klines":
                interval = kwargs.get("interval", "5m")
                limit = kwargs.get("limit", 100)
                klines = self.market_watcher.get_klines(symbol, interval, limit)
                
                # 格式化K线数据
                formatted_klines = []
                for k in klines:
                    formatted_klines.append({
                        "open_time": k[0],
                        "open": float(k[1]),
                        "high": float(k[2]),
                        "low": float(k[3]),
                        "close": float(k[4]),
                        "volume": float(k[5]),
                        "close_time": k[6],
                    })
                
                return ToolResult(
                    success=True,
                    data={
                        "symbol": symbol,
                        "interval": interval,
                        "klines": formatted_klines
                    },
                    metadata={"action": "get_klines", "count": len(formatted_klines)}
                )
            
            elif action == "ticker":
                ticker = self.market_watcher.client.get_symbol_ticker(symbol=symbol)
                return ToolResult(
                    success=True,
                    data={"symbol": symbol, "ticker": ticker},
                    metadata={"action": "get_ticker"}
                )
            
            else:
                return ToolResult(
                    success=False,
                    data=None,
                    error=f"未知的action: {action}，支持: price, klines, ticker"
                )
        
        except Exception as e:
            logger.error(f"MarketTool执行失败: {e}", exc_info=True)
            return ToolResult(
                success=False,
                data=None,
                error=str(e)
            )
    
    def _get_parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["price", "klines", "ticker"],
                    "description": "操作类型：price(价格), klines(K线), ticker(24h统计)"
                },
                "symbol": {
                    "type": "string",
                    "description": "交易对符号，如BTCUSDT"
                },
                "interval": {
                    "type": "string",
                    "description": "K线间隔，如1m, 5m, 1h, 1d",
                    "default": "5m"
                },
                "limit": {
                    "type": "integer",
                    "description": "K线数量",
                    "default": 100
                }
            },
            "required": ["action", "symbol"]
        }

