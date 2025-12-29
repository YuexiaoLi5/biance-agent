#!/usr/bin/env python3
"""
Agent 实测系统

提供完整的实测环境，支持：
- 虚拟货币交易测试
- 实时性能监控
- 自动风险控制
- 详细测试报告
- 渐进式资金投入
"""

import asyncio
import logging
import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
import pandas as pd
import numpy as np
from dataclasses import dataclass, field

# 导入相关模块
from app.simulation.paper_trading import PaperTradingEngine
from app.evaluation.agent_performance_evaluator import AgentPerformanceEvaluator, LiveTestingFramework
from app.agent.planner import Planner
from app.ai.interpreter import AIInterpreter

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@dataclass
class TestingConfiguration:
    """测试配置"""
    # 资金配置
    initial_capital: float = 1000.0
    max_capital: float = 50000.0
    capital_increment_ratio: float = 2.0  # 每阶段资金翻倍

    # 时间配置
    test_duration_days: int = 30
    monitoring_interval_minutes: int = 5
    evaluation_interval_hours: int = 24

    # 风险控制
    max_drawdown_limit: float = 0.1  # 10% 最大回撤
    max_position_size: float = 0.2   # 20% 最大仓位
    stop_loss_percentage: float = 0.05  # 5% 止损

    # 交易配置
    max_trades_per_day: int = 10
    min_trade_interval_minutes: int = 30

    # 评估标准
    min_daily_return: float = -0.02  # -2% 最低日收益
    min_win_rate: float = 45.0       # 45% 最低胜率
    min_sharpe_ratio: float = 0.5    # 0.5 最低夏普比率

    # 自动停止条件
    auto_stop_enabled: bool = True
    auto_stop_conditions: Dict[str, Any] = field(default_factory=lambda: {
        'max_consecutive_losses': 5,
        'max_total_drawdown': 0.15,
        'min_capital_threshold': 500.0
    })


@dataclass
class LiveTestSession:
    """实测会话"""
    session_id: str
    start_time: datetime
    config: TestingConfiguration
    current_stage: int = 1
    current_capital: float = 0.0
    total_trades: int = 0
    winning_trades: int = 0
    total_pnl: float = 0.0
    max_drawdown: float = 0.0
    status: str = "initializing"  # initializing, running, paused, stopped, completed
    last_evaluation: Optional[datetime] = None
    risk_warnings: List[str] = field(default_factory=list)
    emergency_actions: List[Dict[str, Any]] = field(default_factory=list)


class LiveAgentTester:
    """
    Agent实测系统

    提供从开发环境到实盘的完整测试流程：
    - 渐进式资金投入
    - 实时风险监控
    - 自动决策执行
    - 详细性能追踪
    """

    def __init__(self, config: Optional[TestingConfiguration] = None):
        """
        初始化实测系统

        Args:
            config: 测试配置，如果为None使用默认配置
        """
        self.config = config or TestingConfiguration()

        # 初始化组件
        self.ai_interpreter = AIInterpreter()
        self.planner = Planner(self.ai_interpreter)
        self.evaluator = AgentPerformanceEvaluator()

        # 测试状态
        self.session = None
        self.paper_engine = None
        self.market_data = None
        self.symbol = "BTCUSDT"

        # 监控状态
        self.monitoring_active = False
        self.last_trade_time = None
        self.daily_trade_count = 0
        self.consecutive_losses = 0

        # 结果存储
        self.test_results = []
        self.performance_history = []
        self.risk_events = []

        logger.info("🎯 Agent实测系统初始化完成")
        logger.info(f"💰 初始资金: ${self.config.initial_capital}")
        logger.info(f"📅 测试周期: {self.config.test_duration_days} 天")

    def create_test_session(self, session_name: Optional[str] = None) -> LiveTestSession:
        """
        创建测试会话

        Args:
            session_name: 会话名称

        Returns:
            测试会话
        """
        session_id = session_name or f"live_test_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        self.session = LiveTestSession(
            session_id=session_id,
            start_time=datetime.now(),
            config=self.config,
            current_capital=self.config.initial_capital
        )

        # 初始化虚拟交易引擎
        self.paper_engine = PaperTradingEngine(
            initial_balance=self.config.initial_capital,
            fee_rate=0.001,  # 0.1% 手续费
            slippage_rate=0.0005  # 0.05% 滑点
        )

        logger.info(f"📋 测试会话已创建: {session_id}")
        return self.session

    def load_market_data(self, data_path: str, symbol: str = "BTCUSDT"):
        """
        加载市场数据

        Args:
            data_path: 数据文件路径
            symbol: 交易对符号
        """
        try:
            self.market_data = pd.read_csv(data_path)
            self.symbol = symbol

            # 确保时间戳格式正确
            if 'timestamp' in self.market_data.columns:
                self.market_data['timestamp'] = pd.to_datetime(self.market_data['timestamp'])

            # 加载到交易引擎
            self.paper_engine.load_market_data(symbol, self.market_data)

            logger.info(f"📊 市场数据已加载: {symbol}, {len(self.market_data)} 条记录")

        except Exception as e:
            logger.error(f"市场数据加载失败: {e}")
            raise

    async def agent_decision_maker(self,
                                 current_market_state: Dict[str, Any],
                                 account_state: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Agent决策制定

        Args:
            current_market_state: 当前市场状态
            account_state: 账户状态

        Returns:
            交易决策
        """
        try:
            # 构建观察状态
            observation = {
                'market_data': current_market_state,
                'account_info': account_state,
                'risk_limits': {
                    'max_position_size': self.config.max_position_size,
                    'stop_loss_percentage': self.config.stop_loss_percentage
                },
                'trading_limits': {
                    'max_trades_per_day': self.config.max_trades_per_day,
                    'min_trade_interval': self.config.min_trade_interval_minutes
                }
            }

            # 使用Agent生成决策
            decision = await self.planner.plan(
                observation=observation,
                context="""作为专业的量化交易Agent，请基于当前市场状态和账户情况做出交易决策。
                考虑风险管理、仓位控制和市场时机。返回具体的交易信号或持有建议。"""
            )

            # 解析决策
            trading_signal = self._parse_agent_decision(decision, current_market_state, account_state)

            # 风险检查
            if trading_signal:
                if not self._validate_trading_signal(trading_signal, account_state):
                    logger.warning("❌ 交易信号未通过风险检查")
                    return None

            return trading_signal

        except Exception as e:
            logger.error(f"Agent决策制定失败: {e}")
            return None

    def _parse_agent_decision(self,
                            decision: Dict[str, Any],
                            market_state: Dict[str, Any],
                            account_state: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        解析Agent决策

        Args:
            decision: Agent决策
            market_state: 市场状态
            account_state: 账户状态

        Returns:
            交易信号
        """
        try:
            plan_text = decision.get('plan', '').lower()

            signal = None

            # 买入信号
            if any(keyword in plan_text for keyword in ['buy', '买入', 'long', '做多', '开仓']):
                if not account_state.get('has_position', False):
                    quantity = self._calculate_safe_quantity(market_state, account_state)
                    if quantity > 0:
                        signal = {
                            'action': 'buy',
                            'symbol': self.symbol,
                            'quantity': quantity,
                            'type': 'market',
                            'reason': 'Agent买入信号',
                            'confidence': self._extract_confidence(plan_text)
                        }

            # 卖出信号
            elif any(keyword in plan_text for keyword in ['sell', '卖出', 'short', '做空', '平仓']):
                if account_state.get('has_position', False):
                    position_quantity = account_state.get('position_quantity', 0)
                    signal = {
                        'action': 'sell',
                        'symbol': self.symbol,
                        'quantity': position_quantity,
                        'type': 'market',
                        'reason': 'Agent卖出信号',
                        'confidence': self._extract_confidence(plan_text)
                    }

            # 持有信号
            elif any(keyword in plan_text for keyword in ['hold', '持有', '等待', '观望']):
                signal = {
                    'action': 'hold',
                    'reason': 'Agent持有信号'
                }

            return signal

        except Exception as e:
            logger.error(f"决策解析失败: {e}")
            return None

    def _extract_confidence(self, plan_text: str) -> float:
        """提取决策置信度"""
        # 简单的关键词匹配来判断置信度
        high_confidence_words = ['强烈', '非常', 'highly', 'very', 'strong']
        medium_confidence_words = ['相对', '比较', 'moderately', 'fairly']
        low_confidence_words = ['可能', '也许', 'potentially', 'maybe']

        if any(word in plan_text for word in high_confidence_words):
            return 0.8
        elif any(word in plan_text for word in medium_confidence_words):
            return 0.6
        elif any(word in plan_text for word in low_confidence_words):
            return 0.4
        else:
            return 0.5

    def _calculate_safe_quantity(self, market_state: Dict[str, Any], account_state: Dict[str, Any]) -> float:
        """计算安全的交易数量"""
        try:
            current_price = market_state.get('close', 0)
            available_balance = account_state.get('available_balance', 0)

            if current_price <= 0 or available_balance <= 0:
                return 0

            # 计算最大可交易金额（基于可用资金和最大仓位限制）
            max_trade_amount = min(
                available_balance * self.config.max_position_size,
                available_balance * 0.1  # 单次最多使用10%资金
            )

            # 计算数量
            quantity = max_trade_amount / current_price

            # 应用止损限制
            stop_loss_price = current_price * (1 - self.config.stop_loss_percentage)
            potential_loss = quantity * (current_price - stop_loss_price)

            # 确保潜在损失不超过可用资金的5%
            max_loss_limit = available_balance * 0.05
            if potential_loss > max_loss_limit:
                quantity = max_loss_limit / (current_price - stop_loss_price)

            return round(quantity, 6)

        except Exception as e:
            logger.error(f"数量计算失败: {e}")
            return 0

    def _validate_trading_signal(self, signal: Dict[str, Any], account_state: Dict[str, Any]) -> bool:
        """
        验证交易信号

        Args:
            signal: 交易信号
            account_state: 账户状态

        Returns:
            是否有效
        """
        try:
            # 检查交易频率限制
            now = datetime.now()
            if self.last_trade_time:
                time_since_last_trade = (now - self.last_trade_time).total_seconds() / 60
                if time_since_last_trade < self.config.min_trade_interval_minutes:
                    return False

            # 检查每日交易次数限制
            if self.daily_trade_count >= self.config.max_trades_per_day:
                return False

            # 检查仓位大小限制
            if signal['action'] in ['buy', 'sell']:
                quantity = signal['quantity']
                current_price = signal.get('price', 0)
                trade_value = quantity * current_price

                available_balance = account_state.get('available_balance', 0)
                if trade_value > available_balance * self.config.max_position_size:
                    return False

            # 检查风险指标
            current_drawdown = account_state.get('current_drawdown', 0)
            if current_drawdown > self.config.max_drawdown_limit:
                logger.warning(f"当前回撤 ({current_drawdown:.2%}) 超过限制 ({self.config.max_drawdown_limit:.2%})")
                return False

            return True

        except Exception as e:
            logger.error(f"信号验证失败: {e}")
            return False

    async def execute_trading_signal(self, signal: Dict[str, Any]) -> bool:
        """
        执行交易信号

        Args:
            signal: 交易信号

        Returns:
            是否执行成功
        """
        try:
            if signal['action'] == 'hold':
                logger.info("🔄 Agent决定持有当前仓位")
                return True

            # 创建订单
            order_id = self.paper_engine.create_order(
                symbol=signal['symbol'],
                side=signal['action'],
                quantity=signal['quantity'],
                order_type=signal['type']
            )

            # 执行订单
            success = self.paper_engine.execute_order(order_id)

            if success:
                self.last_trade_time = datetime.now()
                self.daily_trade_count += 1
                self.total_trades += 1

                # 更新连续亏损计数
                trade_result = self._analyze_trade_result(order_id)
                if trade_result and trade_result['pnl'] < 0:
                    self.consecutive_losses += 1
                else:
                    self.consecutive_losses = 0

                logger.info(f"✅ 交易执行成功: {signal['action']} {signal['quantity']} {signal['symbol']}")
                logger.info(f"📊 订单ID: {order_id}")

            return success

        except Exception as e:
            logger.error(f"交易执行失败: {e}")
            return False

    def _analyze_trade_result(self, order_id: str) -> Optional[Dict[str, Any]]:
        """分析交易结果"""
        try:
            # 从交易历史中找到该订单
            for trade in reversed(self.paper_engine.trade_history):
                if trade.get('order_id') == order_id:
                    return trade
            return None
        except Exception as e:
            logger.error(f"交易结果分析失败: {e}")
            return None

    async def start_live_testing(self) -> None:
        """
        开始实测

        这是一个长时间运行的进程，会持续监控和交易
        """
        if not self.session or not self.paper_engine:
            raise ValueError("测试会话未初始化")

        self.session.status = "running"
        self.monitoring_active = True

        logger.info("🚀 开始Agent实测...")
        logger.info(f"💰 初始资金: ${self.session.current_capital}")
        logger.info(f"⏱️ 监控间隔: {self.config.monitoring_interval_minutes} 分钟")

        try:
            while self.monitoring_active:
                try:
                    # 检查是否应该停止
                    if self._should_stop_testing():
                        logger.warning("⚠️ 触发自动停止条件")
                        break

                    # 获取当前市场状态
                    market_state = self._get_current_market_state()
                    if not market_state:
                        await asyncio.sleep(60)  # 等待1分钟后重试
                        continue

                    # 获取账户状态
                    account_state = self._get_account_state()

                    # Agent决策
                    signal = await self.agent_decision_maker(market_state, account_state)

                    # 执行交易
                    if signal:
                        await self.execute_trading_signal(signal)

                    # 定期评估
                    await self._periodic_evaluation()

                    # 等待下一个监控周期
                    await asyncio.sleep(self.config.monitoring_interval_minutes * 60)

                except Exception as e:
                    logger.error(f"实测循环出错: {e}")
                    await asyncio.sleep(60)  # 出错后等待1分钟

        except KeyboardInterrupt:
            logger.info("⏹️ 收到停止信号")

        finally:
            self.session.status = "completed"
            await self._finalize_testing()

    def _get_current_market_state(self) -> Optional[Dict[str, Any]]:
        """获取当前市场状态"""
        try:
            # 从历史数据中模拟实时数据
            # 在实际实盘中，这里应该连接实时数据源

            if self.market_data is None or self.market_data.empty:
                return None

            # 选择最新的数据点
            latest_data = self.market_data.iloc[-1]

            market_state = {
                'symbol': self.symbol,
                'timestamp': latest_data.get('timestamp', datetime.now()),
                'open': float(latest_data.get('open', 0)),
                'high': float(latest_data.get('high', 0)),
                'low': float(latest_data.get('low', 0)),
                'close': float(latest_data.get('close', 0)),
                'volume': float(latest_data.get('volume', 0)),
                'current_price': float(latest_data.get('close', 0))
            }

            return market_state

        except Exception as e:
            logger.error(f"获取市场状态失败: {e}")
            return None

    def _get_account_state(self) -> Dict[str, Any]:
        """获取账户状态"""
        try:
            account_summary = self.paper_engine.get_account_summary()

            position = self.paper_engine.positions.get(self.symbol)
            has_position = position is not None and position.quantity > 0

            account_state = {
                'total_balance': account_summary['balance']['total_balance'],
                'available_balance': account_summary['balance']['available_balance'],
                'has_position': has_position,
                'current_drawdown': account_summary['performance']['max_drawdown'],
                'total_pnl': account_summary['performance']['total_pnl'],
                'win_rate': account_summary['performance']['win_rate']
            }

            if has_position:
                account_state.update({
                    'position_quantity': float(position.quantity),
                    'position_avg_price': float(position.avg_price),
                    'position_current_price': float(position.current_price),
                    'unrealized_pnl': float(position.unrealized_pnl)
                })

            return account_state

        except Exception as e:
            logger.error(f"获取账户状态失败: {e}")
            return {}

    def _should_stop_testing(self) -> bool:
        """检查是否应该停止测试"""
        if not self.config.auto_stop_enabled:
            return False

        try:
            account_state = self._get_account_state()
            conditions = self.config.auto_stop_conditions

            # 检查连续亏损
            if self.consecutive_losses >= conditions['max_consecutive_losses']:
                self._record_emergency_action("连续亏损过多", f"{self.consecutive_losses} 次连续亏损")
                return True

            # 检查总回撤
            current_drawdown = account_state.get('current_drawdown', 0)
            if current_drawdown >= conditions['max_total_drawdown']:
                self._record_emergency_action("回撤过大", f"当前回撤: {current_drawdown:.2%}")
                return True

            # 检查资金门槛
            total_balance = account_state.get('total_balance', 0)
            if total_balance <= conditions['min_capital_threshold']:
                self._record_emergency_action("资金不足", f"剩余资金: ${total_balance:.2f}")
                return True

            # 检查测试时间
            elapsed_days = (datetime.now() - self.session.start_time).days
            if elapsed_days >= self.config.test_duration_days:
                logger.info("📅 测试周期已完成")
                return True

            return False

        except Exception as e:
            logger.error(f"停止条件检查失败: {e}")
            return False

    def _record_emergency_action(self, reason: str, details: str):
        """记录紧急行动"""
        action = {
            'timestamp': datetime.now().isoformat(),
            'reason': reason,
            'details': details,
            'account_state': self._get_account_state()
        }

        self.session.emergency_actions.append(action)
        logger.warning(f"🚨 紧急停止: {reason} - {details}")

    async def _periodic_evaluation(self):
        """定期评估"""
        now = datetime.now()

        # 检查是否到了评估时间
        if (self.session.last_evaluation and
            (now - self.session.last_evaluation).total_seconds() < self.config.evaluation_interval_hours * 3600):
            return

        try:
            logger.info("📊 执行定期评估...")

            # 更新会话统计
            account_state = self._get_account_state()
            self.session.total_pnl = account_state.get('total_pnl', 0)
            self.session.max_drawdown = max(self.session.max_drawdown, account_state.get('current_drawdown', 0))
            self.session.last_evaluation = now

            # 记录性能历史
            performance_record = {
                'timestamp': now.isoformat(),
                'account_state': account_state,
                'session_stats': {
                    'total_trades': self.total_trades,
                    'consecutive_losses': self.consecutive_losses,
                    'daily_trades': self.daily_trade_count
                }
            }

            self.performance_history.append(performance_record)

            # 检查风险警告
            risk_warnings = self._check_risk_warnings(account_state)
            if risk_warnings:
                self.session.risk_warnings.extend(risk_warnings)

            logger.info(f"📈 当前总盈亏: ${self.session.total_pnl:.2f}")
            logger.info(f"📉 最大回撤: {self.session.max_drawdown:.2%}")

        except Exception as e:
            logger.error(f"定期评估失败: {e}")

    def _check_risk_warnings(self, account_state: Dict[str, Any]) -> List[str]:
        """检查风险警告"""
        warnings = []

        current_drawdown = account_state.get('current_drawdown', 0)
        if current_drawdown > self.config.max_drawdown_limit * 0.8:
            warnings.append(f"回撤接近限制: {current_drawdown:.2%}")

        win_rate = account_state.get('win_rate', 0)
        if win_rate < self.config.min_win_rate * 0.8:
            warnings.append(f"胜率偏低: {win_rate:.1f}%")

        if self.consecutive_losses >= 3:
            warnings.append(f"连续亏损: {self.consecutive_losses} 次")

        return warnings

    async def _finalize_testing(self):
        """完成测试"""
        logger.info("🏁 实测完成，正在生成最终报告...")

        try:
            # 生成最终报告
            final_report = await self.generate_final_report()

            # 保存测试结果
            self._save_test_results()

            logger.info("✅ 实测完成！")
            logger.info(f"📄 最终报告: {final_report}")

        except Exception as e:
            logger.error(f"测试完成处理失败: {e}")

    async def generate_final_report(self) -> str:
        """生成最终报告"""
        try:
            # 评估最终性能
            final_metrics = self.evaluator.evaluate_from_paper_trading(
                self.paper_engine.trade_history,
                []  # 简化处理
            )

            # 生成HTML报告
            report_path = self.evaluator.generate_performance_report(
                final_metrics,
                f"live_test_final_report_{self.session.session_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
            )

            return report_path

        except Exception as e:
            logger.error(f"最终报告生成失败: {e}")
            return "report_generation_failed"

    def _save_test_results(self):
        """保存测试结果"""
        try:
            results_file = f"live_test_results_{self.session.session_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

            results = {
                'session_info': {
                    'session_id': self.session.session_id,
                    'start_time': self.session.start_time.isoformat(),
                    'end_time': datetime.now().isoformat(),
                    'duration_days': (datetime.now() - self.session.start_time).days,
                    'status': self.session.status
                },
                'configuration': {
                    'initial_capital': self.config.initial_capital,
                    'max_capital': self.config.max_capital,
                    'test_duration_days': self.config.test_duration_days
                },
                'final_statistics': {
                    'total_trades': self.total_trades,
                    'total_pnl': self.session.total_pnl,
                    'max_drawdown': self.session.max_drawdown,
                    'final_balance': self.paper_engine.balance.total_balance + self.session.total_pnl
                },
                'performance_history': self.performance_history,
                'risk_warnings': self.session.risk_warnings,
                'emergency_actions': self.session.emergency_actions,
                'trading_history': self.paper_engine.trade_history
            }

            with open(results_file, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=2, ensure_ascii=False, default=str)

            logger.info(f"💾 测试结果已保存: {results_file}")

        except Exception as e:
            logger.error(f"测试结果保存失败: {e}")

    def stop_testing(self):
        """停止测试"""
        logger.info("⏹️ 正在停止实测...")
        self.monitoring_active = False
        self.session.status = "stopped"


async def run_live_test_example():
    """运行实测示例"""
    # 创建测试配置
    config = TestingConfiguration(
        initial_capital=5000.0,
        test_duration_days=7,  # 测试7天
        monitoring_interval_minutes=1,  # 每分钟检查一次
        max_trades_per_day=5,
        auto_stop_enabled=True
    )

    # 创建实测系统
    tester = LiveAgentTester(config)

    # 创建测试会话
    session = tester.create_test_session("demo_live_test")

    # 加载示例数据（使用现有的Kaggle数据）
    try:
        tester.load_market_data("data/kaggle_crypto/processed_crypto_data.csv")
    except FileNotFoundError:
        logger.error("请先运行数据下载脚本: python data/download_kaggle_crypto.py")
        return

    logger.info("🎯 开始Agent实测演示...")
    logger.info("⚠️ 这是一个模拟环境，不会产生真实交易")
    logger.info("💡 按 Ctrl+C 停止测试")

    try:
        # 开始实测
        await tester.start_live_testing()

    except KeyboardInterrupt:
        logger.info("🛑 用户中断测试")

    finally:
        tester.stop_testing()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Agent实测系统")
    parser.add_argument("--demo", action="store_true", help="运行演示模式")
    parser.add_argument("--data-file", help="市场数据文件路径")
    parser.add_argument("--capital", type=float, default=5000, help="初始资金")
    parser.add_argument("--days", type=int, default=7, help="测试天数")

    args = parser.parse_args()

    if args.demo:
        asyncio.run(run_live_test_example())
    else:
        print("请使用 --demo 参数运行演示，或查看代码了解完整用法")
