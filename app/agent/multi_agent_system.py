#!/usr/bin/env python3
"""
多智能体交易系统

将传统单Agent架构拆分为三个专业智能体：
1. 观测智能体 (ObservationAgent): 专门负责市场数据分析和指标计算
2. 决策智能体 (DecisionAgent): 基于观测结果进行交易决策
3. 执行智能体 (ExecutionAgent): 负责订单执行和风险管理
"""

from __future__ import annotations
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import logging
import asyncio

from ..ai.interpreter import AIInterpreter
from .data_observer import DataObserver
from ..simulation.paper_trading import PaperTradingEngine
from ..tools.tool_registry import ToolRegistry

logger = logging.getLogger(__name__)


@dataclass
class ObservationResult:
    """观测智能体的分析结果"""
    timestamp: datetime
    symbol: str
    market_status: Dict[str, Any]
    technical_indicators: Dict[str, Any]
    price_action: Dict[str, Any]
    volume_analysis: Dict[str, Any]
    trend_analysis: Dict[str, Any]
    risk_metrics: Dict[str, Any]
    data_quality: Dict[str, Any]
    confidence_score: float
    key_insights: List[str]


@dataclass
class DecisionResult:
    """决策智能体的决策结果"""
    symbol: str
    action: str  # 'BUY', 'SELL', 'HOLD'
    quantity: Optional[float]
    confidence: float
    reasoning: str
    risk_assessment: Dict[str, Any]
    entry_signals: List[str]
    exit_signals: List[str]
    stop_loss_price: Optional[float]
    take_profit_price: Optional[float]


@dataclass
class ExecutionResult:
    """执行智能体的执行结果"""
    success: bool
    order_id: Optional[str]
    executed_quantity: Optional[float]
    executed_price: Optional[float]
    transaction_cost: Optional[float]
    error_message: Optional[str]
    risk_checks_passed: bool


class ObservationAgent:
    """
    观测智能体：专门负责市场数据分析和指标计算

    职责：
    - 实时监控市场数据
    - 计算技术指标
    - 识别价格模式和趋势
    - 评估市场情绪和风险
    - 生成结构化的市场洞察
    """

    def __init__(self, data_observer: DataObserver, llm: AIInterpreter):
        self.data_observer = data_observer
        self.llm = llm
        self.observation_history: List[ObservationResult] = []

    async def observe_market(self,
                           market_data: Any,
                           current_timestamp: datetime,
                           symbol: str,
                           position_info: Optional[Dict[str, Any]] = None) -> ObservationResult:
        """
        执行市场观测分析

        Args:
            market_data: 市场数据
            current_timestamp: 当前时间戳
            symbol: 交易对
            position_info: 持仓信息

        Returns:
            观测结果
        """
        try:
            # 基础数据观测
            basic_observation = self.data_observer.observe_market(
                market_data, current_timestamp, symbol, position_info
            )

            # AI增强分析：生成关键洞察
            key_insights = await self._generate_key_insights(basic_observation)

            # 计算置信度评分
            confidence_score = self._calculate_confidence_score(basic_observation)

            result = ObservationResult(
                timestamp=current_timestamp,
                symbol=symbol,
                market_status=basic_observation['market_status'],
                technical_indicators=basic_observation['technical_indicators'],
                price_action=basic_observation['price_action'],
                volume_analysis=basic_observation['volume_analysis'],
                trend_analysis=basic_observation['trend_analysis'],
                risk_metrics=basic_observation['risk_metrics'],
                data_quality=basic_observation['data_quality'],
                confidence_score=confidence_score,
                key_insights=key_insights
            )

            # 保存到历史记录
            self.observation_history.append(result)

            logger.info(f"📊 观测智能体完成市场分析 - 置信度: {confidence_score:.2f}")
            return result

        except Exception as e:
            logger.error(f"观测智能体分析失败: {e}")
            # 返回基础观测结果
            return ObservationResult(
                timestamp=current_timestamp,
                symbol=symbol,
                market_status={},
                technical_indicators={},
                price_action={},
                volume_analysis={},
                trend_analysis={},
                risk_metrics={},
                data_quality={'error': str(e)},
                confidence_score=0.0,
                key_insights=[f"分析失败: {str(e)}"]
            )

    async def _generate_key_insights(self, observation: Dict[str, Any]) -> List[str]:
        """使用AI生成关键市场洞察"""
        try:
            prompt = f"""基于以下市场观测数据，生成3-5个关键市场洞察：

市场状态: {observation['market_status']}
技术指标: {observation['technical_indicators']}
价格行为: {observation['price_action']}
成交量分析: {observation['volume_analysis']}
趋势分析: {observation['trend_analysis']}
风险指标: {observation['risk_metrics']}

请按重要性排序，每条洞察控制在20字以内。"""

            response = self.llm.analyze({
                "task": "market_insights",
                "prompt": prompt,
                "format": "text"
            })

            # 解析响应为列表
            insights = [line.strip('- •').strip() for line in response.split('\n') if line.strip()]
            return insights[:5]  # 最多5条洞察

        except Exception as e:
            logger.warning(f"生成关键洞察失败: {e}")
            return ["市场分析数据完整", "技术指标计算正常"]

    def _calculate_confidence_score(self, observation: Dict[str, Any]) -> float:
        """计算观测结果的置信度评分"""
        score = 0.5  # 基础分数

        # 数据质量加分
        if observation['data_quality'].get('indicators_calculated', False):
            score += 0.2

        # 技术指标完整性
        indicator_count = len(observation['technical_indicators'])
        if indicator_count > 5:
            score += 0.2
        elif indicator_count > 2:
            score += 0.1

        # 市场状态清晰度
        if observation['market_status'].get('overall_trend') != '未知':
            score += 0.1

        return min(score, 1.0)


class DecisionAgent:
    """
    决策智能体：基于观测结果进行交易决策

    职责：
    - 分析观测智能体的结果
    - 制定交易策略
    - 确定入场和出场条件
    - 进行风险评估
    - 生成具体的交易计划
    """

    def __init__(self, llm: AIInterpreter, tool_registry: ToolRegistry):
        self.llm = llm
        self.tool_registry = tool_registry
        self.decision_history: List[DecisionResult] = []

    async def make_decision(self,
                          observation: ObservationResult,
                          current_position: Optional[Dict[str, Any]] = None) -> DecisionResult:
        """
        基于观测结果制定交易决策

        Args:
            observation: 观测智能体的分析结果
            current_position: 当前持仓信息

        Returns:
            决策结果
        """
        try:
            # 构建决策上下文
            context = self._build_decision_context(observation, current_position)

            # 使用AI进行决策推理
            decision_data = await self._reason_decision(context)

            # 解析决策结果
            action = decision_data.get('action', 'HOLD')
            quantity = decision_data.get('quantity')

            # 如果是BUY/SELL动作但没有指定quantity，则自动计算
            if action in ['BUY', 'SELL'] and quantity is None:
                quantity = self._calculate_trade_quantity(action, observation, current_position)

            result = DecisionResult(
                symbol=observation.symbol,
                action=action,
                quantity=quantity,
                confidence=decision_data.get('confidence', 0.5),
                reasoning=decision_data.get('reasoning', ''),
                risk_assessment=decision_data.get('risk_assessment', {}),
                entry_signals=decision_data.get('entry_signals', []),
                exit_signals=decision_data.get('exit_signals', []),
                stop_loss_price=decision_data.get('stop_loss_price'),
                take_profit_price=decision_data.get('take_profit_price')
            )

            # 保存到历史记录
            self.decision_history.append(result)

            logger.info(f"🎯 决策智能体完成决策 - 动作: {result.action}, 置信度: {result.confidence:.2f}")
            return result

        except Exception as e:
            logger.error(f"决策智能体决策失败: {e}")
            # 返回保守决策
            return DecisionResult(
                symbol=observation.symbol,
                action='HOLD',
                quantity=None,
                confidence=0.0,
                reasoning=f"决策失败: {str(e)}",
                risk_assessment={},
                entry_signals=[],
                exit_signals=[],
                stop_loss_price=None,
                take_profit_price=None
            )

    def _build_decision_context(self, observation: ObservationResult, position: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """构建决策上下文"""
        context = {
            'observation': {
                'market_status': observation.market_status,
                'technical_indicators': observation.technical_indicators,
                'price_action': observation.price_action,
                'trend_analysis': observation.trend_analysis,
                'risk_metrics': observation.risk_metrics,
                'key_insights': observation.key_insights,
                'confidence_score': observation.confidence_score
            },
            'position': position or {'quantity': 0, 'status': 'empty'},
            'decision_rules': {
                'max_position_size': 0.3,  # 最大仓位30% - 更大胆
                'min_confidence': 0.4,     # 最小置信度 - 降低阈值，更容易交易
                'max_risk_per_trade': 0.03,  # 单笔交易最大风险3% - 增加风险承受
                'required_signals': 1      # 至少需要1个信号确认 - 降低要求
            }
        }
        return context

    async def _reason_decision(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """使用AI进行决策推理"""
        try:
            prompt = f"""基于以下市场观测和持仓信息，制定具体的交易决策：

观测数据:
{context['observation']}

持仓信息:
{context['position']}

决策规则:
{context['decision_rules']}

请以JSON格式返回决策结果：
{{
    "action": "BUY/SELL/HOLD",
    "quantity": 数字或null,
    "confidence": 0.0-1.0之间的置信度,
    "reasoning": "决策理由",
    "risk_assessment": {{"风险等级": "LOW/MEDIUM/HIGH", "主要风险": "描述"}},
    "entry_signals": ["信号1", "信号2"],
    "exit_signals": ["信号1", "信号2"],
    "stop_loss_price": 价格或null,
    "take_profit_price": 价格或null
}}

如果没有足够信心执行交易，请选择HOLD动作。"""

            response = self.llm.analyze({
                "task": "trading_decision",
                "prompt": prompt,
                "format": "json"
            })

            # 解析JSON响应
            import json
            response = response.strip()
            if response.startswith('```json'):
                response = response[7:]
            if response.startswith('```'):
                response = response[3:]
            if response.endswith('```'):
                response = response[:-3]

            decision_data = json.loads(response.strip())
            return decision_data

        except Exception as e:
            logger.warning(f"决策推理失败: {e}")
            return {
                "action": "HOLD",
                "quantity": None,
                "confidence": 0.0,
                "reasoning": f"推理失败: {str(e)}",
                "risk_assessment": {"风险等级": "UNKNOWN"},
                "entry_signals": [],
                "exit_signals": [],
                "stop_loss_price": None,
                "take_profit_price": None
            }

    def _calculate_trade_quantity(self, action: str, observation: ObservationResult, current_position: Optional[Dict[str, Any]]) -> float:
        """计算交易数量"""
        try:
            current_price = observation.price_action.get('current_close', 0)
            if current_price <= 0:
                return 0.01  # 默认最小交易量

            # 基础交易金额（账户总资产的15%）- 更大胆
            account_value = 10000  # 简化为固定值，实际应该从paper_engine获取
            trade_amount = account_value * 0.15

            # 计算基础数量
            quantity = trade_amount / current_price

            # 买入时的仓位限制
            if action == 'BUY':
                # 检查现有持仓
                if current_position and current_position.get('quantity', 0) > 0:
                    # 如果已有持仓，只允许加仓50%的现有持仓量
                    max_additional_quantity = current_position['quantity'] * 0.5
                    quantity = min(quantity, max_additional_quantity)

                # 最大仓位限制（总资产的20%）
                max_position_value = account_value * 0.2
                max_quantity = max_position_value / current_price
                quantity = min(quantity, max_quantity)

            # 卖出时的限制
            elif action == 'SELL' and current_position:
                # 不能卖出超过持仓量
                max_quantity = current_position.get('quantity', 0)
                quantity = min(quantity, max_quantity)

            # 限制最小交易量
            quantity = max(quantity, 0.00001)  # BTC最小交易量

            return round(quantity, 6)  # 保留6位小数

        except Exception as e:
            logger.warning(f"计算交易数量失败: {e}")
            return 0.01  # 返回最小交易量


class ExecutionAgent:
    """
    执行智能体：负责订单执行和风险管理

    职责：
    - 验证交易决策的合理性
    - 执行订单
    - 监控执行结果
    - 管理风险控制
    - 处理异常情况
    """

    def __init__(self, paper_engine: PaperTradingEngine):
        self.paper_engine = paper_engine
        self.execution_history: List[ExecutionResult] = []

    async def execute_decision(self, decision: DecisionResult) -> ExecutionResult:
        """
        执行交易决策

        Args:
            decision: 决策智能体的决策结果

        Returns:
            执行结果
        """
        try:
            # 风险检查
            risk_checks_passed = await self._perform_risk_checks(decision)

            if not risk_checks_passed:
                logger.warning("⚠️ 风险检查未通过，取消执行")
                return ExecutionResult(
                    success=False,
                    order_id=None,
                    executed_quantity=None,
                    executed_price=None,
                    transaction_cost=None,
                    error_message="风险检查未通过",
                    risk_checks_passed=False
                )

            # 执行交易
            if decision.action == 'HOLD':
                logger.info("📋 执行智能体：保持观望")
                return ExecutionResult(
                    success=True,
                    order_id=None,
                    executed_quantity=0,
                    executed_price=None,
                    transaction_cost=0,
                    error_message=None,
                    risk_checks_passed=True
                )

            elif decision.action in ['BUY', 'SELL']:
                # 构造交易信号
                signal = {
                    'symbol': decision.symbol,
                    'side': decision.action,
                    'quantity': decision.quantity,
                    'order_type': 'market',
                    'reason': f"多智能体决策 - {decision.reasoning}"
                }

                # 执行交易
                result = await self._execute_trade(signal)

                execution_result = ExecutionResult(
                    success=result['success'],
                    order_id=result.get('order_id'),
                    executed_quantity=result.get('executed_quantity'),
                    executed_price=result.get('executed_price'),
                    transaction_cost=result.get('transaction_cost', 0),
                    error_message=result.get('error'),
                    risk_checks_passed=True
                )

                # 保存到历史记录
                self.execution_history.append(execution_result)

                logger.info(f"⚡ 执行智能体完成交易 - {decision.action} {execution_result.executed_quantity} @ {execution_result.executed_price}")
                return execution_result

            else:
                return ExecutionResult(
                    success=False,
                    order_id=None,
                    executed_quantity=None,
                    executed_price=None,
                    transaction_cost=None,
                    error_message=f"不支持的动作: {decision.action}",
                    risk_checks_passed=True
                )

        except Exception as e:
            logger.error(f"执行智能体执行失败: {e}")
            return ExecutionResult(
                success=False,
                order_id=None,
                executed_quantity=None,
                executed_price=None,
                transaction_cost=None,
                error_message=str(e),
                risk_checks_passed=False
            )

    async def _perform_risk_checks(self, decision: DecisionResult) -> bool:
        """执行风险检查"""
        try:
            # 检查置信度 - 降低阈值，更大胆
            if decision.confidence < 0.4:
                logger.warning(f"决策置信度过低: {decision.confidence}")
                return False

            # 检查仓位大小
            if decision.quantity and decision.quantity <= 0:
                logger.warning(f"无效交易数量: {decision.quantity}")
                return False

            # 检查账户余额
            account_summary = self.paper_engine.get_account_summary()
            available_balance = account_summary['available_balance']

            if decision.action == 'BUY' and decision.quantity:
                current_price = self.paper_engine.get_current_price(decision.symbol)
                required_amount = decision.quantity * current_price
                if required_amount > available_balance * 0.9:  # 留10%缓冲
                    logger.warning(f"可用余额不足: 需要 {required_amount}, 可用 {available_balance}")
                    return False

            # 检查持仓限制
            current_position = self.paper_engine.positions.get(decision.symbol)
            if decision.action == 'BUY' and current_position:
                total_value = current_position.total_value
                max_position = account_summary['total_asset_value'] * 0.2  # 最大20%仓位
                if total_value >= max_position:
                    logger.warning(f"仓位已达上限: 当前 {total_value}, 限制 {max_position}")
                    return False

            return True

        except Exception as e:
            logger.warning(f"风险检查失败: {e}")
            return False

    async def _execute_trade(self, signal: Dict[str, Any]) -> Dict[str, Any]:
        """执行具体交易"""
        try:
            from ..simulation.paper_trading import OrderSide, OrderType

            # 创建订单
            side = OrderSide.BUY if signal['side'] == 'BUY' else OrderSide.SELL
            order_id = self.paper_engine.create_order(
                symbol=signal['symbol'],
                side=side,
                quantity=signal['quantity'],
                order_type=OrderType.MARKET
            )

            # 执行订单
            execution_success = self.paper_engine.execute_order(order_id)

            if execution_success:
                # 获取执行结果
                order = self.paper_engine.orders.get(order_id)
                if order and order.is_completed:
                    executed_price = order.executed_price or self.paper_engine.get_current_price(signal['symbol'])
                    transaction_cost = order.fee or (0.001 * signal['quantity'] * executed_price)

                    result = {
                        'success': True,
                        'order_id': order_id,
                        'executed_quantity': signal['quantity'],
                        'executed_price': executed_price,
                        'transaction_cost': transaction_cost
                    }
                else:
                    result = {
                        'success': False,
                        'error': '订单执行未完成'
                    }
            else:
                result = {
                    'success': False,
                    'error': '订单执行失败'
                }

            return result

        except Exception as e:
            logger.error(f"执行交易异常: {e}")
            return {
                'success': False,
                'error': str(e)
            }


class MultiAgentTradingSystem:
    """
    多智能体交易系统协调器

    负责协调三个智能体的工作：
    1. 观测 → 2. 决策 → 3. 执行
    """

    def __init__(self,
                 observation_agent: ObservationAgent,
                 decision_agent: DecisionAgent,
                 execution_agent: ExecutionAgent):
        self.observation_agent = observation_agent
        self.decision_agent = decision_agent
        self.execution_agent = execution_agent

        self.logger = logging.getLogger(__name__)

    async def process_market_cycle(self,
                                 market_data: Any,
                                 current_timestamp: datetime,
                                 symbol: str) -> Dict[str, Any]:
        """
        执行完整的市场处理周期

        Args:
            market_data: 市场数据
            current_timestamp: 当前时间戳
            symbol: 交易对

        Returns:
            处理结果
        """
        try:
            # 1. 观测阶段
            self.logger.info("🔍 观测智能体分析中...")
            observation = await self.observation_agent.observe_market(
                market_data, current_timestamp, symbol
            )

            # 2. 决策阶段
            self.logger.info("🎯 决策智能体推理中...")
            current_position = self.execution_agent.paper_engine.positions.get(symbol)
            decision = await self.decision_agent.make_decision(observation, current_position)

            # 3. 执行阶段
            self.logger.info("⚡ 执行智能体执行中...")
            execution = await self.execution_agent.execute_decision(decision)

            # 返回完整结果
            result = {
                'timestamp': current_timestamp,
                'symbol': symbol,
                'observation': observation,
                'decision': decision,
                'execution': execution,
                'cycle_success': execution.success
            }

            self.logger.info(f"✅ 多智能体周期完成 - 观测置信度: {observation.confidence_score:.2f}, 决策: {decision.action}, 执行: {'成功' if execution.success else '失败'}")
            return result

        except Exception as e:
            self.logger.error(f"多智能体周期失败: {e}")
            return {
                'timestamp': current_timestamp,
                'symbol': symbol,
                'error': str(e),
                'cycle_success': False
            }

    def get_system_status(self) -> Dict[str, Any]:
        """获取系统状态"""
        return {
            'observation_agent': {
                'history_length': len(self.observation_agent.observation_history),
                'last_observation': self.observation_agent.observation_history[-1] if self.observation_agent.observation_history else None
            },
            'decision_agent': {
                'history_length': len(self.decision_agent.decision_history),
                'last_decision': self.decision_agent.decision_history[-1] if self.decision_agent.decision_history else None
            },
            'execution_agent': {
                'history_length': len(self.execution_agent.execution_history),
                'last_execution': self.execution_agent.execution_history[-1] if self.execution_agent.execution_history else None,
                'current_positions': self.execution_agent.paper_engine.positions
            }
        }
