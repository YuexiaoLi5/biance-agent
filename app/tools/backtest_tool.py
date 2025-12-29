from __future__ import annotations

from typing import Any, Dict, List, Optional
from ..tools.tool_registry import BaseTool, ToolResult
from ..market.watcher import MarketWatcher
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class BacktestTool(BaseTool):
    """回测工具：执行策略回测"""
    
    def __init__(self, market_watcher: Optional[MarketWatcher] = None):
        super().__init__(
            name="run_backtest",
            description="执行策略回测，评估交易策略的历史表现"
        )
        self.market_watcher = market_watcher or MarketWatcher()
    
    async def execute(self, **kwargs) -> ToolResult:
        """执行回测"""
        try:
            symbol = kwargs.get("symbol", "BTCUSDT")
            start_date = kwargs.get("start_date")
            end_date = kwargs.get("end_date")
            initial_balance = kwargs.get("initial_balance", 10000.0)
            strategy_rules = kwargs.get("strategy_rules", {})
            
            # 获取历史K线数据
            interval = kwargs.get("interval", "1h")
            klines = self.market_watcher.get_klines(symbol, interval, limit=1000)
            
            if not klines:
                return ToolResult(
                    success=False,
                    data=None,
                    error="无法获取历史数据"
                )
            
            # 简化的回测逻辑
            balance = initial_balance
            position = 0.0  # 持仓数量
            trades = []
            equity_curve = [initial_balance]
            
            # 模拟交易逻辑（简化版）
            for i in range(1, len(klines)):
                current_price = float(klines[i][4])  # close price
                prev_price = float(klines[i-1][4])
                
                # 简单的策略：价格涨幅超过阈值买入，跌幅超过阈值卖出
                price_change_pct = (current_price - prev_price) / prev_price
                
                # 买入信号（示例）
                if price_change_pct > 0.02 and position == 0:  # 涨幅超过2%
                    quantity = balance / current_price * 0.95  # 使用95%资金
                    if quantity > 0:
                        position = quantity
                        balance -= quantity * current_price
                        trades.append({
                            "type": "BUY",
                            "price": current_price,
                            "quantity": quantity,
                            "timestamp": klines[i][0]
                        })
                
                # 卖出信号（示例）
                elif price_change_pct < -0.02 and position > 0:  # 跌幅超过2%
                    balance += position * current_price
                    trades.append({
                        "type": "SELL",
                        "price": current_price,
                        "quantity": position,
                        "timestamp": klines[i][0]
                    })
                    position = 0.0
                
                # 计算当前权益
                current_equity = balance + (position * current_price if position > 0 else 0)
                equity_curve.append(current_equity)
            
            # 计算最终权益
            final_price = float(klines[-1][4])
            final_equity = balance + (position * final_price if position > 0 else 0)
            
            # 计算统计指标
            total_return = (final_equity - initial_balance) / initial_balance * 100
            max_equity = max(equity_curve)
            max_drawdown = (max_equity - min(equity_curve)) / max_equity * 100 if max_equity > 0 else 0
            
            result = {
                "symbol": symbol,
                "initial_balance": initial_balance,
                "final_equity": round(final_equity, 2),
                "total_return": round(total_return, 2),
                "total_trades": len(trades),
                "max_drawdown": round(max_drawdown, 2),
                "trades": trades[-10:],  # 返回最后10笔交易
                "equity_curve": equity_curve[-20:]  # 返回最后20个权益点
            }
            
            return ToolResult(
                success=True,
                data=result,
                metadata={
                    "action": "run_backtest",
                    "period": f"{len(klines)} periods",
                    "interval": interval
                }
            )
        
        except Exception as e:
            logger.error(f"BacktestTool执行失败: {e}", exc_info=True)
            return ToolResult(
                success=False,
                data=None,
                error=str(e)
            )
    
    def _get_parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "symbol": {
                    "type": "string",
                    "description": "交易对符号，如BTCUSDT",
                    "default": "BTCUSDT"
                },
                "start_date": {
                    "type": "string",
                    "description": "回测开始日期（YYYY-MM-DD）"
                },
                "end_date": {
                    "type": "string",
                    "description": "回测结束日期（YYYY-MM-DD）"
                },
                "initial_balance": {
                    "type": "number",
                    "description": "初始资金",
                    "default": 10000.0
                },
                "interval": {
                    "type": "string",
                    "description": "K线间隔",
                    "default": "1h"
                },
                "strategy_rules": {
                    "type": "object",
                    "description": "策略规则配置"
                }
            },
            "required": ["symbol"]
        }

