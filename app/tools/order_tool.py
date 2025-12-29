from __future__ import annotations

from typing import Any, Dict, Optional
from ..tools.tool_registry import BaseTool, ToolResult
from ..market.watcher import MarketWatcher
import logging

logger = logging.getLogger(__name__)


class OrderTool(BaseTool):
    """下单工具：执行交易订单"""
    
    def __init__(self, market_watcher: Optional[MarketWatcher] = None, dry_run: bool = True):
        super().__init__(
            name="place_order",
            description="执行交易订单，包括买入、卖出、限价单、市价单等"
        )
        self.market_watcher = market_watcher or MarketWatcher()
        self.dry_run = dry_run  # 是否模拟交易
    
    async def execute(self, **kwargs) -> ToolResult:
        """执行订单操作"""
        try:
            order_type = kwargs.get("order_type", "MARKET")
            side = kwargs.get("side")  # BUY or SELL
            symbol = kwargs.get("symbol", "BTCUSDT")
            quantity = kwargs.get("quantity")
            price = kwargs.get("price")  # 限价单需要
            
            if not side or side not in ["BUY", "SELL"]:
                return ToolResult(
                    success=False,
                    data=None,
                    error="side 参数必须为 BUY 或 SELL"
                )
            
            if self.dry_run:
                # 模拟交易模式
                current_price = self.market_watcher.get_ticker_price(symbol)
                order_result = {
                    "symbol": symbol,
                    "side": side,
                    "type": order_type,
                    "quantity": quantity,
                    "price": price or current_price,
                    "status": "FILLED",
                    "orderId": f"SIM_{hash(f'{symbol}{side}{quantity}')}",
                    "executedQty": quantity,
                    "dry_run": True
                }
                
                logger.info(f"[模拟交易] {side} {quantity} {symbol} @ {order_result['price']}")
                
                return ToolResult(
                    success=True,
                    data=order_result,
                    metadata={"action": "place_order", "dry_run": True}
                )
            
            # 真实交易模式
            client = self.market_watcher.client
            
            if order_type == "MARKET":
                if side == "BUY":
                    order = client.create_order(
                        symbol=symbol,
                        side=client.SIDE_BUY,
                        type=client.ORDER_TYPE_MARKET,
                        quantity=quantity
                    )
                else:
                    order = client.create_order(
                        symbol=symbol,
                        side=client.SIDE_SELL,
                        type=client.ORDER_TYPE_MARKET,
                        quantity=quantity
                    )
            
            elif order_type == "LIMIT":
                if not price:
                    return ToolResult(
                        success=False,
                        data=None,
                        error="限价单需要提供 price 参数"
                    )
                
                if side == "BUY":
                    order = client.create_order(
                        symbol=symbol,
                        side=client.SIDE_BUY,
                        type=client.ORDER_TYPE_LIMIT,
                        timeInForce=client.TIME_IN_FORCE_GTC,
                        quantity=quantity,
                        price=str(price)
                    )
                else:
                    order = client.create_order(
                        symbol=symbol,
                        side=client.SIDE_SELL,
                        type=client.ORDER_TYPE_LIMIT,
                        timeInForce=client.TIME_IN_FORCE_GTC,
                        quantity=quantity,
                        price=str(price)
                    )
            
            else:
                return ToolResult(
                    success=False,
                    data=None,
                    error=f"不支持的订单类型: {order_type}，支持: MARKET, LIMIT"
                )
            
            logger.info(f"[真实交易] 订单已提交: {order}")
            
            return ToolResult(
                success=True,
                data=order,
                metadata={"action": "place_order", "dry_run": False}
            )
        
        except Exception as e:
            logger.error(f"OrderTool执行失败: {e}", exc_info=True)
            return ToolResult(
                success=False,
                data=None,
                error=str(e)
            )
    
    def _get_parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "order_type": {
                    "type": "string",
                    "enum": ["MARKET", "LIMIT"],
                    "description": "订单类型：MARKET(市价单), LIMIT(限价单)",
                    "default": "MARKET"
                },
                "side": {
                    "type": "string",
                    "enum": ["BUY", "SELL"],
                    "description": "交易方向：BUY(买入), SELL(卖出)"
                },
                "symbol": {
                    "type": "string",
                    "description": "交易对符号，如BTCUSDT",
                    "default": "BTCUSDT"
                },
                "quantity": {
                    "type": "number",
                    "description": "交易数量"
                },
                "price": {
                    "type": "number",
                    "description": "限价单价格（限价单必填）"
                }
            },
            "required": ["side", "quantity", "symbol"]
        }

