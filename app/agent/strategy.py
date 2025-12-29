from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
import logging
from .event_bus import EventBus, Event, EventType
from ..market.watcher import MarketWatcher

logger = logging.getLogger(__name__)


class BaseStrategy(ABC):
    """策略基类：支持模块化扩展"""
    
    def __init__(self, name: str, description: str = ""):
        self.name = name
        self.description = description
        self.active = False
        self.event_bus: Optional[EventBus] = None
        self.market_watcher: Optional[MarketWatcher] = None
    
    @abstractmethod
    def analyze(self, market_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """分析市场数据，返回交易信号"""
        pass
    
    def activate(self, event_bus: EventBus, market_watcher: MarketWatcher):
        """激活策略"""
        self.event_bus = event_bus
        self.market_watcher = market_watcher
        self.active = True
        
        # 订阅市场数据事件
        event_bus.subscribe(
            EventType.MARKET_DATA_UPDATED,
            self._on_market_data,
            async_handler=True
        )
        
        logger.info(f"策略已激活: {self.name}")
    
    def deactivate(self, event_bus: EventBus):
        """停用策略"""
        self.active = False
        
        # 取消订阅
        event_bus.unsubscribe(EventType.MARKET_DATA_UPDATED, self._on_market_data)
        
        logger.info(f"策略已停用: {self.name}")
    
    async def _on_market_data(self, event: Event):
        """处理市场数据事件"""
        if not self.active:
            return
        
        try:
            market_data = event.data
            signal = self.analyze(market_data)
            
            if signal:
                # 发布策略信号
                await self.event_bus.publish(Event(
                    event_type=EventType.STRATEGY_SIGNAL,
                    data={
                        "strategy": self.name,
                        "signal": signal
                    },
                    source=f"Strategy:{self.name}"
                ))
        except Exception as e:
            logger.error(f"策略 {self.name} 分析失败: {e}", exc_info=True)


class SimpleMovingAverageStrategy(BaseStrategy):
    """简单移动平均策略示例"""
    
    def __init__(self, short_period: int = 5, long_period: int = 20):
        super().__init__(
            name="SMA_Strategy",
            description=f"简单移动平均策略 (短期={short_period}, 长期={long_period})"
        )
        self.short_period = short_period
        self.long_period = long_period
    
    def analyze(self, market_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """分析市场数据"""
        prices = market_data.get("recent_prices", [])
        if len(prices) < self.long_period:
            return None
        
        # 计算短期和长期均线
        short_ma = sum(prices[-self.short_period:]) / self.short_period
        long_ma = sum(prices[-self.long_period:]) / self.long_period
        
        current_price = prices[-1]
        
        # 生成信号
        signal = None
        
        # 金叉：短期均线上穿长期均线
        if short_ma > long_ma and prices[-2] <= (sum(prices[-self.long_period-1:-1]) / self.long_period):
            signal = {
                "action": "BUY",
                "confidence": 0.7,
                "reason": f"金叉信号：短期MA({short_ma:.2f}) > 长期MA({long_ma:.2f})",
                "price": current_price
            }
        
        # 死叉：短期均线下穿长期均线
        elif short_ma < long_ma and prices[-2] >= (sum(prices[-self.long_period-1:-1]) / self.long_period):
            signal = {
                "action": "SELL",
                "confidence": 0.7,
                "reason": f"死叉信号：短期MA({short_ma:.2f}) < 长期MA({long_ma:.2f})",
                "price": current_price
            }
        
        return signal


class RSIStrategy(BaseStrategy):
    """RSI 策略示例"""
    
    def __init__(self, rsi_period: int = 14, oversold: float = 30.0, overbought: float = 70.0):
        super().__init__(
            name="RSI_Strategy",
            description=f"RSI策略 (周期={rsi_period}, 超卖={oversold}, 超买={overbought})"
        )
        self.rsi_period = rsi_period
        self.oversold = oversold
        self.overbought = overbought
    
    def analyze(self, market_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """分析市场数据"""
        prices = market_data.get("recent_prices", [])
        if len(prices) < self.rsi_period + 1:
            return None
        
        # 计算RSI（简化版）
        deltas = [prices[i] - prices[i-1] for i in range(1, len(prices))]
        gains = [d if d > 0 else 0 for d in deltas]
        losses = [-d if d < 0 else 0 for d in deltas]
        
        avg_gain = sum(gains[-self.rsi_period:]) / self.rsi_period
        avg_loss = sum(losses[-self.rsi_period:]) / self.rsi_period
        
        if avg_loss == 0:
            rsi = 100.0
        else:
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
        
        current_price = prices[-1]
        signal = None
        
        # 超卖信号
        if rsi < self.oversold:
            signal = {
                "action": "BUY",
                "confidence": 0.6,
                "reason": f"RSI超卖信号：RSI={rsi:.2f} < {self.oversold}",
                "price": current_price,
                "rsi": rsi
            }
        
        # 超买信号
        elif rsi > self.overbought:
            signal = {
                "action": "SELL",
                "confidence": 0.6,
                "reason": f"RSI超买信号：RSI={rsi:.2f} > {self.overbought}",
                "price": current_price,
                "rsi": rsi
            }
        
        return signal


class StrategyRegistry:
    """策略注册表"""
    
    def __init__(self):
        self._strategies: Dict[str, BaseStrategy] = {}
    
    def register(self, strategy: BaseStrategy):
        """注册策略"""
        self._strategies[strategy.name] = strategy
        logger.info(f"注册策略: {strategy.name}")
    
    def get_strategy(self, name: str) -> Optional[BaseStrategy]:
        """获取策略"""
        return self._strategies.get(name)
    
    def list_strategies(self) -> List[BaseStrategy]:
        """列出所有策略"""
        return list(self._strategies.values())
    
    def unregister(self, name: str):
        """取消注册策略"""
        if name in self._strategies:
            del self._strategies[name]
            logger.info(f"取消注册策略: {name}")

