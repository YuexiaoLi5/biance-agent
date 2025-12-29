#!/usr/bin/env python3
"""
Kaggle 数据集 Agent 评估脚本

使用真实的加密货币数据集对Agent进行全面评估，包括：
- 数据加载和预处理
- 虚拟交易回测
- 性能指标计算
- 详细报告生成
- 实盘测试模拟
"""

import asyncio
import logging
import argparse
from pathlib import Path
import pandas as pd
from typing import Dict, List, Optional, Any
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# 导入自定义模块
from data.download_kaggle_crypto import CryptoDatasetManager
from app.simulation.paper_trading import PaperTradingEngine, BacktestEngine
from app.evaluation.agent_performance_evaluator import (
    AgentPerformanceEvaluator,
    LiveTestingFramework,
    PerformanceMetrics
)
from app.agent.planner import Planner
from app.ai.interpreter import AIInterpreter
from app.agent.data_observer import DataObserver
from app.agent.trading_agent import TradingAgent
from app.agent.event_bus import EventBus
from app.agent.strategy import StrategyRegistry

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class KaggleDatasetEvaluator:
    """Kaggle数据集评估器"""

    def __init__(self, dataset_path: Optional[str] = None):
        """
        初始化评估器

        Args:
            dataset_path: 数据集路径，如果为None则自动下载
        """
        self.dataset_path = dataset_path
        self.dataset_manager = CryptoDatasetManager()
        self.market_data = None
        self.symbol = "BTCUSDT"  # 默认交易对

        # 初始化Agent相关组件
        self.ai_interpreter = AIInterpreter()
        self.data_observer = DataObserver()  # 数据感知器

        # 创建简单的mock工具注册表
        from app.tools.tool_registry import ToolResult

        class MockTool:
            def __init__(self, name):
                self.name = name

            def get_schema(self):
                return {
                    "name": self.name,
                    "description": f"Mock tool {self.name}",
                    "parameters": {"type": "object", "properties": {}}
                }

            async def execute(self, **kwargs):
                return ToolResult(
                    success=True,
                    data=f"Mock {self.name} executed with params: {kwargs}",
                    error=None,
                    metadata={"tool": self.name, "params": kwargs}
                )

        class MockToolRegistry:
            def __init__(self):
                self._tools = {
                    "get_market_data": MockTool("get_market_data"),
                    "analyze_market": MockTool("analyze_market"),
                    "execute_trade": MockTool("execute_trade")
                }

            def get_tool(self, name: str):
                return self._tools.get(name)

            def get_tools_schema(self):
                return [tool.get_schema() for tool in self._tools.values()]

        # 创建简单的mock工具注册表
        class MockTool:
            def __init__(self, name):
                self.name = name

            def get_schema(self):
                return {
                    "name": self.name,
                    "description": f"Mock tool {self.name}",
                    "parameters": {"type": "object", "properties": {}}
                }

            async def execute(self, **kwargs):
                return ToolResult(
                    success=True,
                    data=f"Mock {self.name} executed with params: {kwargs}",
                    error=None,
                    metadata={"tool": self.name, "params": kwargs}
                )

        class MockToolRegistry:
            def __init__(self):
                self._tools = {
                    "get_market_data": MockTool("get_market_data"),
                    "analyze_market": MockTool("analyze_market"),
                    "execute_trade": MockTool("execute_trade")
                }

            def get_tool(self, name: str):
                return self._tools.get(name)

            def get_tools_schema(self):
                return [tool.get_schema() for tool in self._tools.values()]

        # 初始化完整的事件总线和策略注册表
        self.event_bus = EventBus()
        self.strategy_registry = StrategyRegistry()

        # 初始化完整的TradingAgent
        self.trading_agent = TradingAgent(
            tool_registry=MockToolRegistry(),
            event_bus=self.event_bus,
            strategy_registry=self.strategy_registry
        )

        # 保留planner作为备用
        self.planner = Planner(MockToolRegistry(), llm_provider=self.ai_interpreter)

        # 初始化评估组件
        self.paper_engine = PaperTradingEngine(initial_balance=10000, max_leverage=5.0)
        self.backtest_engine = BacktestEngine(self.paper_engine)
        self.performance_evaluator = AgentPerformanceEvaluator()
        self.live_testing = LiveTestingFramework(self.paper_engine)

    async def setup_dataset(self, dataset_key: str = "price_history") -> bool:
        """
        设置数据集

        Args:
            dataset_key: 数据集键名

        Returns:
            是否设置成功
        """
        try:
            logger.info(f"🔄 设置 {dataset_key} 数据集...")

            if self.dataset_path and Path(self.dataset_path).exists():
                # 使用指定的数据集文件
                logger.info(f"📁 使用指定数据集: {self.dataset_path}")
                processed_path = self.dataset_path
            else:
                # 下载数据集
                processed_path = self.dataset_manager.setup_dataset(dataset_key)
                if not processed_path:
                    return False

            # 加载数据
            self.market_data = pd.read_csv(processed_path)
            logger.info(f"📊 数据集已加载: {len(self.market_data)} 行")

            # 加载到虚拟交易引擎
            self.paper_engine.load_market_data(self.symbol, self.market_data)

            # 确定交易对
            if 'symbol' in self.market_data.columns:
                unique_symbols = self.market_data['symbol'].unique()
                if len(unique_symbols) == 1:
                    self.symbol = unique_symbols[0]
                else:
                    logger.info(f"📈 数据集包含多个交易对: {unique_symbols}")
                    # 选择BTC相关的交易对
                    btc_symbols = [s for s in unique_symbols if 'BTC' in s.upper()]
                    if btc_symbols:
                        self.symbol = btc_symbols[0]
                        self.market_data = self.market_data[self.market_data['symbol'] == self.symbol]

            logger.info(f"🎯 评估交易对: {self.symbol}")
            return True

        except Exception as e:
            logger.error(f"❌ 数据集设置失败: {e}")
            return False

    async def agent_trading_strategy(self,
                               market_state: Dict[str, Any],
                               engine: PaperTradingEngine) -> List[Dict[str, Any]]:
        """
        Agent交易策略 - 使用专业的数据感知器进行市场分析

        Args:
            market_state: 当前市场状态
            engine: 交易引擎

        Returns:
            交易信号列表
        """
        signals = []

        try:
            # 获取当前持仓信息
            position = engine.positions.get(self.symbol)
            position_info = None
            has_position = position and position.quantity > 0

            if has_position:
                position_info = {
                    'quantity': float(position.quantity),
                    'avg_price': float(position.avg_price),
                    'current_pnl': float(position.unrealized_pnl),
                    'pnl_percentage': float((position.unrealized_pnl / (position.quantity * position.avg_price)) * 100),
                    'status': '持有' if position.unrealized_pnl >= 0 else '亏损'
                }

            # 使用数据感知器生成完整的观察状态
            current_timestamp = pd.to_datetime(market_state['timestamp'])
            observation = self.data_observer.observe_market(
                market_data=self.market_data,
                current_timestamp=current_timestamp,
                symbol=self.symbol,
                position_info=position_info
            )

            # 添加交易决策上下文
            observation['decision_context'] = {
                'available_actions': ['buy', 'sell', 'hold'],
                'risk_constraints': {
                    'max_position_size': 0.2,  # 最大仓位20%
                    'stop_loss_pct': 0.05,     # 止损5%
                    'take_profit_pct': 0.10   # 止盈10%
                },
                'trading_capital': 10000,  # 可用资金
                'current_position': has_position
            }

            # 使用完整的TradingAgent进行ReAct推理
            plan = await self.trading_agent.plan(observation)

            # 解析Agent的交易决策
            signals = self._extract_trading_signals(plan, market_state, has_position)

        except Exception as e:
            logger.error(f"Agent策略执行失败: {e}")
            import traceback
            traceback.print_exc()
            # 返回空信号，避免中断
            signals = []

        return signals

    def _simple_trading_strategy(self, market_state: Dict[str, Any], has_position: bool) -> List[Dict[str, Any]]:
        """简单的交易策略作为fallback"""
        signals = []

        # 简单的趋势判断（示例）
        current_price = market_state['close']

        if not has_position:
            # 简单的买入信号
            if current_price > market_state.get('open', current_price) * 1.002:  # 价格上涨0.2%
                quantity = self._calculate_position_size(market_state)
                if quantity > 0:
                    signals.append({
                        'symbol': self.symbol,
                        'side': 'buy',
                        'quantity': quantity,
                        'order_type': 'market',
                        'reason': '价格上涨信号（简单策略）'
                    })
        else:
            # 简单的卖出信号
            if current_price < market_state.get('open', current_price) * 0.998:  # 价格下跌0.2%
                position = self.paper_engine.positions.get(self.symbol)
                if position:
                    signals.append({
                        'symbol': self.symbol,
                        'side': 'sell',
                        'quantity': float(position.quantity),
                        'order_type': 'market',
                        'reason': '价格下跌信号（简单策略）'
                    })

        return signals

    def _extract_trading_signals(self,
                               plan,
                               market_state: Dict[str, Any],
                               has_position: bool) -> List[Dict[str, Any]]:
        """
        从Agent计划中提取交易信号

        Args:
            plan: Agent生成的计划 (TradingPlan对象或字典)
            market_state: 市场状态
            has_position: 是否有持仓

        Returns:
            交易信号列表
        """
        signals = []

        try:
            # 处理TradingPlan对象或字典
            if hasattr(plan, 'reasoning'):
                # TradingPlan对象
                plan_text = plan.reasoning.lower()
                actions = plan.actions if hasattr(plan, 'actions') else []
            else:
                # 字典格式
                plan_text = plan.get('plan', '').lower()
                actions = plan.get('actions', [])

            # 从推理文本中提取信号
            if any(keyword in plan_text for keyword in ['buy', '买入', 'long', '做多', '开仓', '买入信号']):
                if not has_position:  # 只有在空仓时才买入
                    quantity = self._calculate_position_size(market_state)
                    if quantity > 0:
                        signals.append({
                            'symbol': self.symbol,
                            'side': 'buy',
                            'quantity': quantity,
                            'order_type': 'market',
                            'reason': 'Agent ReAct推理建议买入'
                        })

            elif any(keyword in plan_text for keyword in ['sell', '卖出', 'short', '做空', '平仓', '卖出信号']) and has_position:
                # 卖出信号
                position = self.paper_engine.positions.get(self.symbol)
                if position:
                    signals.append({
                        'symbol': self.symbol,
                        'side': 'sell',
                        'quantity': float(position.quantity),
                        'order_type': 'market',
                        'reason': 'Agent ReAct推理建议卖出'
                    })

            # 从actions中提取信号 - 支持加仓策略
            for action in actions:
                if isinstance(action, dict):
                    action_type = action.get('tool', '').lower()
                    if 'buy' in action_type:
                        # Agent建议买入 - 允许加仓，计算合适的仓位大小
                        max_position_size = self._calculate_max_position_size(market_state)
                        current_position_size = engine.positions.get(self.symbol).quantity if has_position else 0

                        # 计算可以加仓的数量（不超过最大仓位限制）
                        available_size = max_position_size - float(current_position_size)
                        if available_size > 0:
                            quantity = min(self._calculate_position_size(market_state), available_size)
                            if quantity > 0:
                                signals.append({
                                    'symbol': self.symbol,
                                    'side': 'buy',
                                    'quantity': quantity,
                                    'order_type': 'market',
                                    'reason': f"Agent买入{'(加仓)' if has_position else ''}: {action.get('reason', '市场机会')}"
                                })
                    elif 'sell' in action_type and has_position:
                        # Agent建议卖出 - 有持仓时卖出全部
                        position = engine.positions.get(self.symbol)
                        if position:
                            signals.append({
                                'symbol': self.symbol,
                                'side': 'sell',
                                'quantity': float(position.quantity),
                                'order_type': 'market',
                                'reason': f"Agent卖出: {action.get('reason', '风险管理')}"
                            })

        except Exception as e:
            logger.error(f"交易信号解析失败: {e}")
            # 返回空信号，避免中断评估
            signals = []

        return signals

    def _calculate_position_size(self, market_state: Dict[str, Any]) -> float:
        """计算仓位大小"""
        # 简单的固定百分比仓位管理
        # 可以改进为更复杂的仓位管理策略

        available_balance = float(self.paper_engine.balance.available_balance)
        current_price = market_state['close']

        # 使用可用资金的10%作为单次交易金额
        trade_amount = available_balance * 0.1
        quantity = trade_amount / current_price

        # 限制最大仓位
        max_quantity = available_balance * 0.5 / current_price  # 最大50%资金
        quantity = min(quantity, max_quantity)

        return round(quantity, 6)  # 保留6位小数

    def _calculate_max_position_size(self, market_state: Dict[str, Any]) -> float:
        """计算最大允许仓位大小（用于加仓限制）"""
        total_balance = float(self.paper_engine.balance.total_balance)
        current_price = market_state['close']

        # 最大仓位：账户总余额的50% (留有余地进行加仓)
        max_position_value = total_balance * 0.5
        max_quantity = max_position_value / current_price

        return round(max_quantity, 6)

    def _calculate_leverage(self, reasoning_text: str, base_leverage: float = 1.0) -> float:
        """根据信号强度计算杠杆倍数"""
        try:
            reasoning_lower = reasoning_text.lower()

            # 强信号指标
            strong_signals = [
                '强烈', '非常', '显著', '重大', '突破', '确认',
                'strong', 'significant', 'breakout', 'confirmed',
                '高概率', '确定性'
            ]

            # 中等信号指标
            medium_signals = [
                '可能', '倾向', '机会', 'potential', 'chance',
                'moderate', 'reasonable'
            ]

            leverage = base_leverage

            # 检查强信号
            if any(signal in reasoning_lower for signal in strong_signals):
                leverage = min(leverage * 3.0, 5.0)  # 最高5x杠杆
            # 检查中等信号
            elif any(signal in reasoning_lower for signal in medium_signals):
                leverage = min(leverage * 2.0, 3.0)  # 最高3x杠杆
            # 默认1x杠杆
            else:
                leverage = 1.0

            return round(leverage, 1)

        except Exception as e:
            logger.warning(f"计算杠杆失败: {e}")
            return 1.0

    async def run_full_evaluation(self,
                                start_date: Optional[str] = None,
                                end_date: Optional[str] = None) -> Dict[str, Any]:
        """
        运行完整评估流程

        Args:
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)

        Returns:
            评估结果
        """
        logger.info("🚀 开始完整Agent评估流程...")

        # 设置默认时间范围：最后10天（2024-12-20至2024-12-30）
        if not start_date:
            start_date = '2024-12-20'
        if not end_date:
            end_date = '2024-12-30'
            logger.info(f"📅 使用默认时间范围：2024年最后3个月 ({start_date} 至 2024-12-29)")

        # 过滤数据时间范围
        eval_data = self.market_data.copy()
        if start_date:
            eval_data = eval_data[eval_data['timestamp'] >= start_date]
        if end_date:
            eval_data = eval_data[eval_data['timestamp'] <= end_date]

        if eval_data.empty:
            raise ValueError("指定时间范围内没有数据")

        logger.info(f"📅 评估时间范围: {eval_data['timestamp'].min()} 至 {eval_data['timestamp'].max()}")
        logger.info(f"📊 评估数据点数: {len(eval_data)}")

        # 运行回测
        logger.info("🏃 运行Agent策略回测...")
        backtest_results = await self.backtest_engine.run_backtest(
            self.agent_trading_strategy,
            eval_data,
            self.symbol
        )

        # 评估性能
        logger.info("📊 计算性能指标...")
        # 构建账户历史（简化为单个最终余额记录）
        account_summary = self.paper_engine.get_account_summary()
        performance = account_summary['performance']
        balance = account_summary['balance']

        account_history = [{
            'timestamp': pd.Timestamp.now(),
            'total_asset_value': performance['total_asset_value'],
            'available_balance': balance['available_balance'],
            'positions_value': performance['total_asset_value'] - balance['available_balance']
        }]

        performance_metrics = self.performance_evaluator.evaluate_from_paper_trading(
            self.paper_engine.trade_history,
            account_history
        )

        # 生成详细报告
        logger.info("📄 生成评估报告...")
        report_path = self.performance_evaluator.generate_performance_report(
            performance_metrics,
            f"kaggle_agent_evaluation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
        )

        # 导出交易结果
        results_export = self.paper_engine.export_results(
            f"kaggle_trading_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        logger.info(f"📄 交易结果已导出: {results_export}")

        # 构建完整结果
        evaluation_results = {
            'dataset_info': {
                'symbol': self.symbol,
                'data_points': len(eval_data),
                'time_range': {
                    'start': str(eval_data['timestamp'].min()),
                    'end': str(eval_data['timestamp'].max())
                }
            },
            'backtest_results': backtest_results,
            'performance_metrics': performance_metrics.to_dict(),
            'trade_summary': {
                'total_trades': len(self.paper_engine.trade_history),
                'winning_trades': sum(1 for t in self.paper_engine.trade_history if t.get('pnl', 0) > 0),
                'total_volume': sum(abs(t.get('total_value', 0)) for t in self.paper_engine.trade_history)
            },
            'reports': {
                'performance_report': report_path,
                'trading_results': results_export
            },
            'evaluation_timestamp': datetime.now().isoformat()
        }

        logger.info("✅ Agent评估完成！")
        logger.info("📊 关键指标:")
        logger.info(f"   总收益率: {performance_metrics.total_return * 100:.2f}%")
        logger.info(f"   年化收益率: {performance_metrics.annual_return * 100:.2f}%")
        logger.info(f"   夏普比率: {performance_metrics.sharpe_ratio:.2f}")
        logger.info(f"   胜率: {performance_metrics.win_rate:.2f}%")
        logger.info(f"   最大回撤: {performance_metrics.max_drawdown * 100:.2f}%")
        logger.info(f"   总交易次数: {performance_metrics.total_trades}")

        return evaluation_results

    async def run_live_testing_simulation(self,
                                        max_stages: int = 3,
                                        initial_capital: float = 1000) -> Dict[str, Any]:
        """
        运行实盘测试模拟

        Args:
            max_stages: 最大测试阶段数
            initial_capital: 初始资金

        Returns:
            测试结果
        """
        logger.info("🧪 开始实盘测试模拟...")

        # 创建测试计划
        test_plan = self.live_testing.create_test_plan(
            initial_capital=initial_capital,
            max_capital=10000,
            stages=max_stages
        )

        test_results = []
        passed_stages = 0

        for stage in range(1, max_stages + 1):
            try:
                logger.info(f"🏁 执行测试阶段 {stage}/{max_stages}")

                # 运行阶段测试
                stage_result = await self.live_testing.run_stage_test(
                    stage=stage,
                    strategy_func=self.agent_trading_strategy,
                    market_data=self.market_data,
                    symbol=self.symbol
                )

                test_results.append(stage_result)

                if stage_result['success']:
                    passed_stages += 1
                    logger.info(f"✅ 阶段 {stage} 通过测试")
                else:
                    logger.warning(f"❌ 阶段 {stage} 未通过测试")
                    break  # 如果阶段失败，停止测试

            except Exception as e:
                logger.error(f"阶段 {stage} 测试失败: {e}")
                break

        # 生成测试总结
        testing_summary = {
            'total_stages': max_stages,
            'passed_stages': passed_stages,
            'success_rate': passed_stages / max_stages * 100,
            'stage_results': test_results,
            'recommendation': self._generate_live_testing_recommendation(passed_stages, max_stages)
        }

        logger.info("✅ 实盘测试模拟完成")
        logger.info(f"📊 通过阶段: {passed_stages}/{max_stages}")
        logger.info(f"🎯 成功率: {testing_summary['success_rate']:.1f}%")

        return testing_summary

    def _generate_live_testing_recommendation(self, passed: int, total: int) -> str:
        """生成实盘测试建议"""
        success_rate = passed / total

        if success_rate >= 0.8:
            return "强烈推荐进入实盘交易"
        elif success_rate >= 0.6:
            return "建议在严格风险控制下尝试实盘交易"
        elif success_rate >= 0.4:
            return "需要进一步优化策略后再考虑实盘交易"
        else:
            return "策略表现不佳，建议重新设计"


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="Kaggle数据集Agent评估")
    parser.add_argument(
        "--dataset",
        choices=["price_history", "market_data", "analysis_data"],
        default="price_history",
        help="要评估的数据集"
    )
    parser.add_argument(
        "--data-file",
        help="指定数据集文件路径（可选）"
    )
    parser.add_argument(
        "--start-date",
        help="评估开始日期 (YYYY-MM-DD)"
    )
    parser.add_argument(
        "--end-date",
        help="评估结束日期 (YYYY-MM-DD)"
    )
    parser.add_argument(
        "--live-test",
        action="store_true",
        help="运行实盘测试模拟"
    )
    parser.add_argument(
        "--capital",
        type=float,
        default=10000,
        help="初始资金 (默认: 10000)"
    )
    parser.add_argument(
        "--stages",
        type=int,
        default=3,
        help="实盘测试阶段数 (默认: 3)"
    )

    args = parser.parse_args()

    try:
        # 初始化评估器
        evaluator = KaggleDatasetEvaluator(dataset_path=args.data_file)

        # 设置数据集
        if not await evaluator.setup_dataset(args.dataset):
            logger.error("数据集设置失败")
            return

        # 运行完整评估
        logger.info("=" * 60)
        logger.info("🤖 开始 Agent 评估流程")
        logger.info("=" * 60)

        evaluation_results = await evaluator.run_full_evaluation(
            start_date=args.start_date,
            end_date=args.end_date
        )

        # 打印关键结果
        print("\n" + "=" * 60)
        print("📊 评估结果总结")
        print("=" * 60)
        metrics = evaluation_results['performance_metrics']
        print(f"总收益率: {metrics['total_return'] * 100:.2f}%")
        print(f"年化收益率: {metrics['annual_return'] * 100:.2f}%")
        print(f"夏普比率: {metrics['sharpe_ratio']:.2f}")
        print(f"胜率: {metrics['win_rate']:.2f}%")
        print(f"最大回撤: {metrics['max_drawdown'] * 100:.2f}%")
        print(f"总交易次数: {metrics['total_trades']}")
        print(f"平均交易持续时间: {metrics['avg_trade_duration']:.1f} 小时")

        # 打印交易历史摘要
        trade_history = evaluation_results['trade_summary']
        print("\n📈 交易历史摘要:")
        print(f"总交易次数: {trade_history['total_trades']}")
        print(f"盈利交易: {trade_history['winning_trades']}")
        print(f"总交易量: ${trade_history['total_volume']:.2f}")

        # 显示前几笔交易详情
        if len(evaluator.paper_engine.trade_history) > 0:
            print("\n🔍 前3笔交易详情:")
            for i, trade in enumerate(evaluator.paper_engine.trade_history[:3]):
                print(f"交易{i+1}: {trade.get('side', 'N/A')} {trade.get('quantity', 0):.6f} @ ${trade.get('price', 0):.2f}, PNL: ${trade.get('pnl', 0):.2f}")
        else:
            print("❌ 没有交易记录")

        # 显示账户余额变化详情
        if hasattr(evaluator.paper_engine, 'account_history') and evaluator.paper_engine.account_history:
            print(f"\n💰 账户余额变化详情 (共{len(evaluator.paper_engine.account_history)}笔变化):")
            for i, change in enumerate(evaluator.paper_engine.account_history[:5]):  # 显示前5笔变化
                print(f"变化{i+1}: {change['event']} | {change['symbol']} {change['side']} {change['quantity']} @ ${change['price']:.2f}")
                print(f"  杠杆: {change['leverage']}x | 手续费: ${change['fees']:.2f}")
                print(f"  变化前余额: ${change['before_balance']['available_balance']:.2f}")
                print(f"  变化后余额: ${change['after_balance']['available_balance']:.2f}")
                print(f"  保证金使用: ${change['after_balance']['margin_used']:.2f}")
                if change.get('pnl', 0) != 0:
                    print(f"  盈亏: ${change['pnl']:.2f}")
                print()

            if len(evaluator.paper_engine.account_history) > 5:
                print(f"...还有{len(evaluator.paper_engine.account_history) - 5}笔变化")
        else:
            print("\n❌ 没有账户变化记录")

        # 显示Token消耗统计
        token_usage = evaluator.ai_interpreter.total_tokens
        print(f"\n🔥 Token消耗统计:")
        print(f"总Token消耗: {token_usage:,} tokens")
        print(f"预估费用: ${(token_usage / 1000000 * 0.5):.4f} (DeepSeek V3)")

        print(f"\n📄 详细报告: {evaluation_results['reports']['performance_report']}")
        print(f"📈 交易记录: {evaluation_results['reports']['trading_results']}")

        # 运行实盘测试模拟
        if args.live_test:
            print("\n" + "=" * 60)
            print("🧪 实盘测试模拟")
            print("=" * 60)

            live_results = await evaluator.run_live_testing_simulation(
                max_stages=args.stages,
                initial_capital=args.capital
            )

            print(f"通过阶段: {live_results['passed_stages']}/{live_results['total_stages']}")
            print(f"成功率: {live_results['success_rate']:.1f}%")
            print(f"建议: {live_results['recommendation']}")

        print("\n✅ Agent评估流程完成！")

    except Exception as e:
        logger.error(f"评估过程中出错: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
