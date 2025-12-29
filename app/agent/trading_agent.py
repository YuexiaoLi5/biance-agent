from __future__ import annotations

from typing import Any, Dict, List, Optional
from enum import Enum
import asyncio
import logging
from .event_bus import EventBus, Event, EventType
from .planner import Planner, TradingPlan
from .executor import Executor, ExecutionResult
from .strategy import BaseStrategy, StrategyRegistry
from ..tools.tool_registry import ToolRegistry
from ..market.watcher import MarketWatcher

logger = logging.getLogger(__name__)


class AgentState(Enum):
    """Agent 状态"""
    IDLE = "idle"
    OBSERVING = "observing"
    PLANNING = "planning"
    EXECUTING = "executing"
    PAUSED = "paused"
    ERROR = "error"


class TradingAgent:
    """交易 Agent：实现感知-规划-执行闭环"""
    
    def __init__(
        self,
        tool_registry: ToolRegistry,
        market_watcher: Optional[MarketWatcher] = None,
        event_bus: Optional[EventBus] = None,
        strategy_registry: Optional[StrategyRegistry] = None
    ):
        self.tool_registry = tool_registry
        self.market_watcher = market_watcher or MarketWatcher()
        self.event_bus = event_bus or EventBus()
        self.strategy_registry = strategy_registry or StrategyRegistry()
        
        # 核心组件
        self.planner = Planner(tool_registry, self.event_bus)
        self.executor = Executor(tool_registry, self.event_bus)
        
        # Agent 状态
        self.state = AgentState.IDLE
        self.current_strategy: Optional[BaseStrategy] = None
        self.observation_history: List[Dict[str, Any]] = []
        self.plan_history: List[TradingPlan] = []
        self.execution_history: List[ExecutionResult] = []
        
        # 配置
        self.symbols: List[str] = ["BTCUSDT"]
        self.auto_trading = False
        self.max_history = 100
        
        # 订阅事件
        self._setup_event_handlers()
    
    def _setup_event_handlers(self):
        """设置事件处理器"""
        # 订阅市场数据更新事件
        self.event_bus.subscribe(
            EventType.MARKET_DATA_UPDATED,
            self._on_market_data_updated,
            async_handler=True
        )
        
        # 订阅策略信号事件
        self.event_bus.subscribe(
            EventType.STRATEGY_SIGNAL,
            self._on_strategy_signal,
            async_handler=True
        )
    
    async def _on_market_data_updated(self, event: Event):
        """处理市场数据更新事件"""
        if self.state == AgentState.IDLE and self.auto_trading:
            await self.run_cycle()
    
    async def _on_strategy_signal(self, event: Event):
        """处理策略信号事件"""
        signal = event.data.get("signal")
        if signal and signal.get("action") in ["BUY", "SELL"]:
            logger.info(f"收到策略信号: {signal}")
            if self.auto_trading:
                await self.run_cycle()
    
    async def observe(self, symbol: Optional[str] = None) -> Dict[str, Any]:
        """感知：收集市场数据和环境信息"""
        self.state = AgentState.OBSERVING
        
        try:
            symbol = symbol or self.symbols[0]
            
            # 获取市场数据
            market_tool = self.tool_registry.get_tool("get_market_data")
            if market_tool:
                price_result = await market_tool.execute(action="price", symbol=symbol)
                klines_result = await market_tool.execute(
                    action="klines",
                    symbol=symbol,
                    interval="5m",
                    limit=100
                )
                
                observation = {
                    "symbol": symbol,
                    "timestamp": asyncio.get_event_loop().time(),
                    "price": price_result.data.get("price") if price_result.success else None,
                    "klines": klines_result.data.get("klines") if klines_result.success else [],
                    "market_state": "active"
                }
                
                # 计算基础指标
                if observation["klines"]:
                    closes = [k["close"] for k in observation["klines"][-20:]]
                    if closes:
                        observation["recent_prices"] = closes
                        observation["price_change"] = (closes[-1] - closes[0]) / closes[0] if len(closes) > 1 else 0
                
                # 保存观察历史
                self.observation_history.append(observation)
                if len(self.observation_history) > self.max_history:
                    self.observation_history.pop(0)
                
                # 发布观察完成事件
                await self.event_bus.publish(Event(
                    event_type=EventType.MARKET_DATA_UPDATED,
                    data=observation,
                    source="TradingAgent"
                ))
                
                return observation
            
            return {"symbol": symbol, "error": "无法获取市场数据"}
        
        except Exception as e:
            logger.error(f"观察失败: {e}", exc_info=True)
            self.state = AgentState.ERROR
            return {"error": str(e)}
    
    async def plan(self, observation: Dict[str, Any]) -> TradingPlan:
        """规划：生成交易计划"""
        self.state = AgentState.PLANNING
        
        try:
            # 获取当前策略上下文
            context = {
                "current_strategy": self.current_strategy.name if self.current_strategy else None,
                "recent_observations": self.observation_history[-5:],
                "recent_plans": [p.__dict__ for p in self.plan_history[-3:]]
            }
            
            # 调用规划器
            plan = await self.planner.plan(observation, context)
            
            # 保存计划历史
            self.plan_history.append(plan)
            if len(self.plan_history) > self.max_history:
                self.plan_history.pop(0)
            
            return plan
        
        except Exception as e:
            logger.error(f"规划失败: {e}", exc_info=True)
            self.state = AgentState.ERROR
            return TradingPlan(
                reasoning=f"规划失败: {str(e)}",
                actions=[],
                risk_constraints={},
                confidence=0.0
            )
    
    async def execute(self, plan: TradingPlan) -> ExecutionResult:
        """执行：执行交易计划"""
        self.state = AgentState.EXECUTING
        
        try:
            # 构建执行上下文
            context = {
                "current_strategy": self.current_strategy.name if self.current_strategy else None,
                "observation_history": self.observation_history[-5:],
                "plan_history": [p.__dict__ for p in self.plan_history[-3:]]
            }
            
            # 调用执行器
            result = await self.executor.execute_plan(plan, context)
            
            # 保存执行历史
            self.execution_history.append(result)
            if len(self.execution_history) > self.max_history:
                self.execution_history.pop(0)
            
            return result
        
        except Exception as e:
            logger.error(f"执行失败: {e}", exc_info=True)
            self.state = AgentState.ERROR
            result = ExecutionResult()
            result.errors.append(str(e))
            result.success = False
            return result
    
    async def run_cycle(self, symbol: Optional[str] = None) -> Dict[str, Any]:
        """运行一个完整的感知-规划-执行循环"""
        try:
            # 1. 感知
            observation = await self.observe(symbol)
            if "error" in observation:
                return {"success": False, "error": observation["error"], "stage": "observe"}
            
            # 2. 规划
            plan = await self.plan(observation)
            if plan.confidence < 0.3:
                logger.warning(f"计划信心度较低: {plan.confidence}，跳过执行")
                self.state = AgentState.IDLE
                return {
                    "success": False,
                    "error": "计划信心度不足",
                    "confidence": plan.confidence,
                    "stage": "plan"
                }
            
            # 3. 执行
            result = await self.execute(plan)
            
            # 4. 反馈循环：将执行结果反馈给规划器（用于下一轮规划）
            feedback = result.feedback
            
            # 更新状态
            self.state = AgentState.IDLE
            
            return {
                "success": result.success,
                "observation": observation,
                "plan": plan.__dict__,
                "execution_result": {
                    "success": result.success,
                    "errors": result.errors,
                    "feedback": feedback
                }
            }
        
        except Exception as e:
            logger.error(f"运行循环失败: {e}", exc_info=True)
            self.state = AgentState.ERROR
            return {"success": False, "error": str(e)}
    
    def activate_strategy(self, strategy_name: str) -> bool:
        """激活策略"""
        strategy = self.strategy_registry.get_strategy(strategy_name)
        if strategy:
            if self.current_strategy:
                self.current_strategy.deactivate(self.event_bus)
            
            self.current_strategy = strategy
            strategy.activate(self.event_bus, self.market_watcher)
            
            # 发布策略激活事件
            asyncio.create_task(self.event_bus.publish(Event(
                event_type=EventType.STRATEGY_ACTIVATED,
                data={"strategy": strategy_name},
                source="TradingAgent"
            )))
            
            logger.info(f"策略已激活: {strategy_name}")
            return True
        
        logger.error(f"策略不存在: {strategy_name}")
        return False
    
    def deactivate_strategy(self):
        """停用当前策略"""
        if self.current_strategy:
            strategy_name = self.current_strategy.name
            self.current_strategy.deactivate(self.event_bus)
            self.current_strategy = None
            
            # 发布策略停用事件
            asyncio.create_task(self.event_bus.publish(Event(
                event_type=EventType.STRATEGY_DEACTIVATED,
                data={"strategy": strategy_name},
                source="TradingAgent"
            )))
            
            logger.info(f"策略已停用: {strategy_name}")
    
    def set_symbols(self, symbols: List[str]):
        """设置监控的交易对"""
        self.symbols = symbols
    
    def set_auto_trading(self, enabled: bool):
        """设置自动交易模式"""
        self.auto_trading = enabled
        logger.info(f"自动交易模式: {'开启' if enabled else '关闭'}")

