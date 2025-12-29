from __future__ import annotations

from typing import Optional
from .trading_agent import TradingAgent
from .strategy import StrategyRegistry, SimpleMovingAverageStrategy, RSIStrategy
from .event_bus import EventBus
from ..tools.tool_registry import ToolRegistry
from ..tools.market_tool import MarketTool
from ..tools.indicator_tool import IndicatorTool
from ..tools.order_tool import OrderTool
from ..tools.backtest_tool import BacktestTool
from ..market.watcher import MarketWatcher
from ..ai.interpreter import AIInterpreter
import logging

logger = logging.getLogger(__name__)


def create_trading_agent(
    dry_run: bool = True,
    auto_trading: bool = False,
    symbols: Optional[list] = None
) -> TradingAgent:
    """创建并初始化交易 Agent"""
    
    # 1. 创建工具注册表并注册所有工具
    tool_registry = ToolRegistry()
    market_watcher = MarketWatcher()
    
    # 注册工具
    market_tool = MarketTool(market_watcher)
    indicator_tool = IndicatorTool()
    order_tool = OrderTool(market_watcher, dry_run=dry_run)
    backtest_tool = BacktestTool(market_watcher)
    
    tool_registry.register(market_tool)
    tool_registry.register(indicator_tool)
    tool_registry.register(order_tool)
    tool_registry.register(backtest_tool)
    
    logger.info("工具注册完成")
    
    # 2. 创建事件总线
    event_bus = EventBus()
    logger.info("事件总线已创建")
    
    # 3. 创建策略注册表并注册策略
    strategy_registry = StrategyRegistry()
    
    # 注册示例策略
    sma_strategy = SimpleMovingAverageStrategy(short_period=5, long_period=20)
    rsi_strategy = RSIStrategy(rsi_period=14, oversold=30.0, overbought=70.0)
    
    strategy_registry.register(sma_strategy)
    strategy_registry.register(rsi_strategy)
    
    logger.info("策略注册完成")
    
    # 4. 创建交易 Agent
    agent = TradingAgent(
        tool_registry=tool_registry,
        market_watcher=market_watcher,
        event_bus=event_bus,
        strategy_registry=strategy_registry
    )
    
    # 配置 Agent
    if symbols:
        agent.set_symbols(symbols)
    agent.set_auto_trading(auto_trading)
    
    logger.info("交易 Agent 创建完成")
    
    return agent

