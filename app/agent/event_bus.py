from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Callable, Optional
from dataclasses import dataclass
from datetime import datetime
import asyncio
import logging

logger = logging.getLogger(__name__)


class EventType(Enum):
    """事件类型枚举"""
    # 市场事件
    MARKET_DATA_UPDATED = "market_data_updated"
    PRICE_CHANGE = "price_change"
    VOLUME_SURGE = "volume_surge"
    
    # 交易事件
    ORDER_PLACED = "order_placed"
    ORDER_FILLED = "order_filled"
    ORDER_CANCELLED = "order_cancelled"
    
    # 策略事件
    STRATEGY_SIGNAL = "strategy_signal"
    STRATEGY_ACTIVATED = "strategy_activated"
    STRATEGY_DEACTIVATED = "strategy_deactivated"
    
    # Agent事件
    AGENT_STATE_CHANGED = "agent_state_changed"
    PLANNING_STARTED = "planning_started"
    PLANNING_COMPLETED = "planning_completed"
    EXECUTION_STARTED = "execution_started"
    EXECUTION_COMPLETED = "execution_completed"
    
    # 风险事件
    RISK_LIMIT_EXCEEDED = "risk_limit_exceeded"
    STOP_LOSS_TRIGGERED = "stop_loss_triggered"
    
    # 系统事件
    ERROR = "error"
    WARNING = "warning"


@dataclass
class Event:
    """事件数据类"""
    event_type: EventType
    data: Dict[str, Any]
    timestamp: Optional[datetime] = None
    source: Optional[str] = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


class EventBus:
    """事件总线：实现事件驱动架构"""
    
    def __init__(self):
        self._subscribers: Dict[EventType, List[Callable[[Event], None]]] = {}
        self._async_subscribers: Dict[EventType, List[Callable[[Event], Any]]] = {}
        self._event_history: List[Event] = []
        self._max_history = 1000
    
    def subscribe(self, event_type: EventType, handler: Callable[[Event], None], async_handler: bool = False):
        """订阅事件（同步处理器）"""
        if async_handler:
            if event_type not in self._async_subscribers:
                self._async_subscribers[event_type] = []
            self._async_subscribers[event_type].append(handler)
        else:
            if event_type not in self._subscribers:
                self._subscribers[event_type] = []
            self._subscribers[event_type].append(handler)
        
        logger.debug(f"订阅事件: {event_type.value}")
    
    def unsubscribe(self, event_type: EventType, handler: Callable[[Event], None]):
        """取消订阅"""
        if event_type in self._subscribers:
            if handler in self._subscribers[event_type]:
                self._subscribers[event_type].remove(handler)
        if event_type in self._async_subscribers:
            if handler in self._async_subscribers[event_type]:
                self._async_subscribers[event_type].remove(handler)
    
    async def publish(self, event: Event):
        """发布事件（异步）"""
        # 保存到历史记录
        self._event_history.append(event)
        if len(self._event_history) > self._max_history:
            self._event_history.pop(0)
        
        # 通知同步订阅者
        if event.event_type in self._subscribers:
            for handler in self._subscribers[event.event_type]:
                try:
                    handler(event)
                except Exception as e:
                    logger.error(f"事件处理器执行失败: {e}", exc_info=True)
        
        # 通知异步订阅者
        if event.event_type in self._async_subscribers:
            tasks = []
            for handler in self._async_subscribers[event.event_type]:
                try:
                    tasks.append(handler(event))
                except Exception as e:
                    logger.error(f"异步事件处理器执行失败: {e}", exc_info=True)
            
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)
        
        logger.debug(f"发布事件: {event.event_type.value}")
    
    def publish_sync(self, event: Event):
        """发布事件（同步，用于同步处理器）"""
        self._event_history.append(event)
        if len(self._event_history) > self._max_history:
            self._event_history.pop(0)
        
        if event.event_type in self._subscribers:
            for handler in self._subscribers[event.event_type]:
                try:
                    handler(event)
                except Exception as e:
                    logger.error(f"事件处理器执行失败: {e}", exc_info=True)
    
    def get_history(self, event_type: Optional[EventType] = None, limit: int = 100) -> List[Event]:
        """获取事件历史"""
        events = self._event_history
        if event_type:
            events = [e for e in events if e.event_type == event_type]
        return events[-limit:]
    
    def clear_history(self):
        """清空事件历史"""
        self._event_history.clear()

