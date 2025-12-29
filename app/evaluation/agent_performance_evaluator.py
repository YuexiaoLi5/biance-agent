#!/usr/bin/env python3
"""
Agent 表现评估器

提供全面的交易Agent评估框架，包括：
- 盈利能力分析
- 风险指标计算
- 交易行为分析
- 基准比较
- 统计显著性检验
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
import pandas as pd
import numpy as np
from scipy import stats
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import json

from ..ai.interpreter import AIInterpreter

logger = logging.getLogger(__name__)


class EvaluationMetric(Enum):
    """评估指标"""
    TOTAL_RETURN = "total_return"
    ANNUAL_RETURN = "annual_return"
    VOLATILITY = "volatility"
    SHARPE_RATIO = "sharpe_ratio"
    SORTINO_RATIO = "sortino_ratio"
    MAX_DRAWDOWN = "max_drawdown"
    CALMAR_RATIO = "calmar_ratio"
    WIN_RATE = "win_rate"
    PROFIT_FACTOR = "profit_factor"
    AVG_WIN = "avg_win"
    AVG_LOSS = "avg_loss"
    LARGEST_WIN = "largest_win"
    LARGEST_LOSS = "largest_loss"
    TOTAL_TRADES = "total_trades"
    AVG_TRADE_DURATION = "avg_trade_duration"
    RECOVERY_FACTOR = "recovery_factor"


@dataclass
class PerformanceMetrics:
    """性能指标"""
    # 收益指标
    total_return: float = 0.0
    annual_return: float = 0.0
    daily_returns: List[float] = field(default_factory=list)

    # 风险指标
    volatility: float = 0.0
    sharpe_ratio: float = 0.0
    sortino_ratio: float = 0.0
    max_drawdown: float = 0.0
    calmar_ratio: float = 0.0

    # 交易指标
    win_rate: float = 0.0
    profit_factor: float = 0.0
    total_trades: int = 0
    avg_trade_duration: float = 0.0

    # 盈亏分布
    avg_win: float = 0.0
    avg_loss: float = 0.0
    largest_win: float = 0.0
    largest_loss: float = 0.0

    # 其他指标
    recovery_factor: float = 0.0
    alpha: float = 0.0  # 相对于基准的超额收益
    beta: float = 0.0   # 相对于基准的波动性
    correlation: float = 0.0  # 相关性
    tracking_error: float = 0.0  # 跟踪误差

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'total_return': self.total_return,
            'annual_return': self.annual_return,
            'volatility': self.volatility,
            'sharpe_ratio': self.sharpe_ratio,
            'sortino_ratio': self.sortino_ratio,
            'max_drawdown': self.max_drawdown,
            'calmar_ratio': self.calmar_ratio,
            'win_rate': self.win_rate,
            'profit_factor': self.profit_factor,
            'total_trades': self.total_trades,
            'avg_trade_duration': self.avg_trade_duration,
            'avg_win': self.avg_win,
            'avg_loss': self.avg_loss,
            'largest_win': self.largest_win,
            'largest_loss': self.largest_loss,
            'recovery_factor': self.recovery_factor,
            'alpha': self.alpha,
            'beta': self.beta,
            'correlation': self.correlation,
            'tracking_error': self.tracking_error
        }


@dataclass
class BenchmarkComparison:
    """基准比较"""
    benchmark_name: str
    benchmark_return: float
    agent_return: float
    alpha: float  # 超额收益
    beta: float   # 相对波动性
    correlation: float  # 相关性
    tracking_error: float  # 跟踪误差

    def to_dict(self) -> Dict[str, Any]:
        return {
            'benchmark_name': self.benchmark_name,
            'benchmark_return': self.benchmark_return,
            'agent_return': self.agent_return,
            'alpha': self.alpha,
            'beta': self.beta,
            'correlation': self.correlation,
            'tracking_error': self.tracking_error
        }


class AgentPerformanceEvaluator:
    """
    Agent 表现评估器

    提供全面的量化评估，包括：
    - 传统金融指标
    - 交易策略特有指标
    - 风险调整收益指标
    - 基准比较
    - 统计检验
    """

    def __init__(self, risk_free_rate: float = 0.02):
        """
        初始化评估器

        Args:
            risk_free_rate: 无风险利率（年化，默认2%）
        """
        self.risk_free_rate = risk_free_rate
        self.logger = logging.getLogger(__name__)

    def evaluate_from_paper_trading(self,
                                   trade_history: List[Dict[str, Any]],
                                   account_history: List[Dict[str, Any]],
                                   benchmark_data: Optional[pd.DataFrame] = None) -> PerformanceMetrics:
        """
        从虚拟交易结果评估Agent表现

        Args:
            trade_history: 交易历史记录
            account_history: 账户历史记录
            benchmark_data: 基准数据（可选）

        Returns:
            性能指标
        """
        metrics = PerformanceMetrics()

        if not trade_history or not account_history:
            self.logger.warning("没有交易或账户历史数据")
            return metrics

        # 转换数据格式
        trades_df = pd.DataFrame(trade_history)
        account_df = pd.DataFrame(account_history)

        # 计算基础指标
        self._calculate_basic_metrics(metrics, trades_df, account_df)
        self._calculate_risk_metrics(metrics, account_df)
        self._calculate_trade_metrics(metrics, trades_df)
        self._calculate_advanced_metrics(metrics, trades_df, account_df)

        # 基准比较
        if benchmark_data is not None:
            benchmark_comparison = self._compare_with_benchmark(metrics, account_df, benchmark_data)
            metrics.alpha = benchmark_comparison.alpha
            metrics.beta = benchmark_comparison.beta
            metrics.correlation = benchmark_comparison.correlation
            metrics.tracking_error = benchmark_comparison.tracking_error

        return metrics

    def _calculate_basic_metrics(self,
                               metrics: PerformanceMetrics,
                               trades_df: pd.DataFrame,
                               account_df: pd.DataFrame):
        """计算基础收益指标"""
        if account_df.empty:
            return

        # 总收益率
        initial_balance = account_df['total_asset_value'].iloc[0]
        final_balance = account_df['total_asset_value'].iloc[-1]
        metrics.total_return = (final_balance - initial_balance) / initial_balance

        # 年化收益率（假设日频数据）
        days = len(account_df)
        if days > 0:
            metrics.annual_return = (1 + metrics.total_return) ** (365 / days) - 1

        # 日收益率
        metrics.daily_returns = []
        for i in range(1, len(account_df)):
            prev_value = account_df['total_asset_value'].iloc[i-1]
            curr_value = account_df['total_asset_value'].iloc[i]
            daily_return = (curr_value - prev_value) / prev_value
            metrics.daily_returns.append(daily_return)

    def _calculate_risk_metrics(self, metrics: PerformanceMetrics, account_df: pd.DataFrame):
        """计算风险指标"""
        if not metrics.daily_returns:
            return

        returns = np.array(metrics.daily_returns)

        # 波动率（年化）
        metrics.volatility = np.std(returns) * np.sqrt(252)  # 252个交易日

        # 夏普比率
        excess_returns = returns - self.risk_free_rate/252  # 日无风险利率
        if np.std(excess_returns) > 0:
            metrics.sharpe_ratio = np.mean(excess_returns) / np.std(excess_returns) * np.sqrt(252)

        # 索提诺比率
        downside_returns = returns[returns < 0]
        if len(downside_returns) > 0 and np.std(downside_returns) > 0:
            metrics.sortino_ratio = np.mean(excess_returns) / np.std(downside_returns) * np.sqrt(252)

        # 最大回撤
        metrics.max_drawdown = self._calculate_max_drawdown(account_df['total_asset_value'].values)

        # 卡玛比率
        if metrics.max_drawdown > 0:
            metrics.calmar_ratio = metrics.annual_return / abs(metrics.max_drawdown)

    def _calculate_max_drawdown(self, values: np.ndarray) -> float:
        """计算最大回撤"""
        peak = values[0]
        max_drawdown = 0

        for value in values:
            if value > peak:
                peak = value
            drawdown = (peak - value) / peak
            max_drawdown = max(max_drawdown, drawdown)

        return max_drawdown

    def _calculate_trade_metrics(self, metrics: PerformanceMetrics, trades_df: pd.DataFrame):
        """计算交易指标"""
        if trades_df.empty:
            return

        metrics.total_trades = len(trades_df)

        # 胜率和盈亏分布
        if 'pnl' in trades_df.columns:
            pnl_values = trades_df['pnl'].values
            winning_trades = pnl_values[pnl_values > 0]
            losing_trades = pnl_values[pnl_values < 0]

            if len(pnl_values) > 0:
                metrics.win_rate = len(winning_trades) / len(pnl_values) * 100

            if len(winning_trades) > 0:
                metrics.avg_win = np.mean(winning_trades)
                metrics.largest_win = np.max(winning_trades)

            if len(losing_trades) > 0:
                metrics.avg_loss = abs(np.mean(losing_trades))
                metrics.largest_loss = abs(np.min(losing_trades))

            # 盈利因子
            total_win = np.sum(winning_trades)
            total_loss = abs(np.sum(losing_trades))
            if total_loss > 0:
                metrics.profit_factor = total_win / total_loss

        # 平均交易持续时间
        if 'entry_time' in trades_df.columns and 'exit_time' in trades_df.columns:
            durations = (pd.to_datetime(trades_df['exit_time']) - pd.to_datetime(trades_df['entry_time'])).dt.total_seconds() / 3600  # 小时
            metrics.avg_trade_duration = np.mean(durations) if len(durations) > 0 else 0

    def _calculate_advanced_metrics(self,
                                  metrics: PerformanceMetrics,
                                  trades_df: pd.DataFrame,
                                  account_df: pd.DataFrame):
        """计算高级指标"""
        # 恢复因子
        if metrics.max_drawdown > 0:
            metrics.recovery_factor = metrics.total_return / metrics.max_drawdown

    def _compare_with_benchmark(self,
                               metrics: PerformanceMetrics,
                               account_df: pd.DataFrame,
                               benchmark_data: pd.DataFrame) -> BenchmarkComparison:
        """与基准比较"""
        # 简化的基准比较实现
        # 实际应该对齐时间序列并计算更精确的指标

        benchmark_returns = benchmark_data['close'].pct_change().dropna().values
        agent_returns = np.array(metrics.daily_returns)

        # 确保长度匹配
        min_length = min(len(benchmark_returns), len(agent_returns))
        benchmark_returns = benchmark_returns[:min_length]
        agent_returns = agent_returns[:min_length]

        # 计算相关性
        correlation = np.corrcoef(agent_returns, benchmark_returns)[0, 1] if min_length > 1 else 0

        # 计算beta（波动性相对基准）
        benchmark_vol = np.std(benchmark_returns)
        if benchmark_vol > 0:
            beta = np.std(agent_returns) / benchmark_vol
        else:
            beta = 0

        # 计算alpha（超额收益）
        benchmark_total_return = np.prod(1 + benchmark_returns) - 1
        alpha = metrics.total_return - benchmark_total_return

        # 跟踪误差
        tracking_error = np.std(agent_returns - benchmark_returns) * np.sqrt(252)

        return BenchmarkComparison(
            benchmark_name="Market Index",
            benchmark_return=benchmark_total_return,
            agent_return=metrics.total_return,
            alpha=alpha,
            beta=beta,
            correlation=correlation,
            tracking_error=tracking_error
        )

    def statistical_tests(self,
                         agent_metrics: PerformanceMetrics,
                         benchmark_metrics: Optional[PerformanceMetrics] = None) -> Dict[str, Any]:
        """
        统计检验

        Args:
            agent_metrics: Agent指标
            benchmark_metrics: 基准指标（可选）

        Returns:
            检验结果
        """
        results = {}

        # 正态性检验（Shapiro-Wilk测试）
        if agent_metrics.daily_returns:
            stat, p_value = stats.shapiro(agent_metrics.daily_returns)
            results['normality_test'] = {
                'statistic': stat,
                'p_value': p_value,
                'is_normal': p_value > 0.05
            }

        # 与基准比较的t检验
        if benchmark_metrics and agent_metrics.daily_returns and benchmark_metrics.daily_returns:
            agent_returns = np.array(agent_metrics.daily_returns)
            bench_returns = np.array(benchmark_metrics.daily_returns[:len(agent_returns)])

            t_stat, p_value = stats.ttest_ind(agent_returns, bench_returns)
            results['mean_difference_test'] = {
                't_statistic': t_stat,
                'p_value': p_value,
                'significant': p_value < 0.05
            }

        return results

    def generate_performance_report(self,
                                  metrics: PerformanceMetrics,
                                  output_path: str = None) -> str:
        """
        生成性能报告

        Args:
            metrics: 性能指标
            output_path: 输出路径

        Returns:
            报告文件路径
        """
        if not output_path:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = f"agent_performance_report_{timestamp}.html"

        # 生成HTML报告
        html_content = self._generate_html_report(metrics)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        self.logger.info(f"📊 性能报告已生成: {output_path}")
        return output_path

    def _generate_html_report(self, metrics: PerformanceMetrics) -> str:
        """生成HTML格式的性能报告"""
        def format_percent(value: float) -> str:
            return f"{value:.2f}%"

        def format_currency(value: float) -> str:
            return f"${value:.2f}"

        html = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Agent 性能评估报告</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 40px; }}
        .metric-group {{ margin-bottom: 30px; border: 1px solid #ddd; padding: 20px; border-radius: 8px; }}
        .metric {{ display: inline-block; margin: 10px; padding: 10px; background: #f5f5f5; border-radius: 4px; }}
        .metric-name {{ font-weight: bold; color: #333; }}
        .metric-value {{ font-size: 18px; color: #007bff; }}
        .positive {{ color: #28a745; }}
        .negative {{ color: #dc3545; }}
        .warning {{ color: #ffc107; }}
        h1, h2 {{ color: #333; }}
    </style>
</head>
<body>
    <h1>🤖 Agent 性能评估报告</h1>
    <p><strong>生成时间:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>

    <div class="metric-group">
        <h2>💰 收益指标</h2>
        <div class="metric">
            <div class="metric-name">总收益率</div>
            <div class="metric-value {'positive' if metrics.total_return > 0 else 'negative'}">{format_percent(metrics.total_return * 100)}</div>
        </div>
        <div class="metric">
            <div class="metric-name">年化收益率</div>
            <div class="metric-value {'positive' if metrics.annual_return > 0 else 'negative'}">{format_percent(metrics.annual_return * 100)}</div>
        </div>
        <div class="metric">
            <div class="metric-name">Alpha (超额收益)</div>
            <div class="metric-value {'positive' if metrics.alpha > 0 else 'negative'}">{format_percent(metrics.alpha * 100)}</div>
        </div>
    </div>

    <div class="metric-group">
        <h2>⚠️ 风险指标</h2>
        <div class="metric">
            <div class="metric-name">年化波动率</div>
            <div class="metric-value">{format_percent(metrics.volatility * 100)}</div>
        </div>
        <div class="metric">
            <div class="metric-name">最大回撤</div>
            <div class="metric-value negative">{format_percent(metrics.max_drawdown * 100)}</div>
        </div>
        <div class="metric">
            <div class="metric-name">夏普比率</div>
            <div class="metric-value {'positive' if metrics.sharpe_ratio > 1 else 'warning'}">{metrics.sharpe_ratio:.2f}</div>
        </div>
        <div class="metric">
            <div class="metric-name">卡玛比率</div>
            <div class="metric-value {'positive' if metrics.calmar_ratio > 1 else 'warning'}">{metrics.calmar_ratio:.2f}</div>
        </div>
    </div>

    <div class="metric-group">
        <h2>📈 交易指标</h2>
        <div class="metric">
            <div class="metric-name">胜率</div>
            <div class="metric-value {'positive' if metrics.win_rate > 50 else 'warning'}">{format_percent(metrics.win_rate)}</div>
        </div>
        <div class="metric">
            <div class="metric-name">盈利因子</div>
            <div class="metric-value {'positive' if metrics.profit_factor > 1 else 'negative'}">{metrics.profit_factor:.2f}</div>
        </div>
        <div class="metric">
            <div class="metric-name">总交易次数</div>
            <div class="metric-value">{metrics.total_trades}</div>
        </div>
        <div class="metric">
            <div class="metric-name">平均交易持续时间</div>
            <div class="metric-value">{metrics.avg_trade_duration:.1f} 小时</div>
        </div>
    </div>

    <div class="metric-group">
        <h2>💹 盈亏分布</h2>
        <div class="metric">
            <div class="metric-name">平均盈利</div>
            <div class="metric-value positive">{format_currency(metrics.avg_win)}</div>
        </div>
        <div class="metric">
            <div class="metric-name">平均亏损</div>
            <div class="metric-value negative">{format_currency(metrics.avg_loss)}</div>
        </div>
        <div class="metric">
            <div class="metric-name">最大盈利</div>
            <div class="metric-value positive">{format_currency(metrics.largest_win)}</div>
        </div>
        <div class="metric">
            <div class="metric-name">最大亏损</div>
            <div class="metric-value negative">{format_currency(metrics.largest_loss)}</div>
        </div>
    </div>

    <div class="metric-group">
        <h2>📊 基准比较</h2>
        <div class="metric">
            <div class="metric-name">Beta (相对波动性)</div>
            <div class="metric-value">{metrics.beta:.2f}</div>
        </div>
        <div class="metric">
            <div class="metric-name">相关性</div>
            <div class="metric-value">{metrics.correlation:.2f}</div>
        </div>
        <div class="metric">
            <div class="metric-name">跟踪误差</div>
            <div class="metric-value">{format_percent(metrics.tracking_error * 100)}</div>
        </div>
    </div>

    <h2>💡 评估建议</h2>
    <ul>
        {self._generate_recommendations(metrics)}
    </ul>
</body>
</html>
        """

        return html

    def _generate_recommendations(self, metrics: PerformanceMetrics) -> str:
        """生成评估建议"""
        recommendations = []

        if metrics.sharpe_ratio < 1:
            recommendations.append("<li><strong>风险调整收益不足:</strong> 夏普比率低于1，建议优化风险管理策略</li>")

        if metrics.win_rate < 50:
            recommendations.append("<li><strong>胜率偏低:</strong> 胜率低于50%，考虑改进入场时机选择</li>")

        if metrics.max_drawdown > 0.2:
            recommendations.append("<li><strong>回撤过大:</strong> 最大回撤超过20%，建议增加止损机制</li>")

        if metrics.profit_factor < 1.5:
            recommendations.append("<li><strong>盈利因子不足:</strong> 盈利因子低于1.5，平均盈利不足以覆盖亏损</li>")

        if metrics.total_trades < 50:
            recommendations.append("<li><strong>交易样本不足:</strong> 总交易次数较少，评估结果可能不稳定</li>")

        if not recommendations:
            recommendations.append("<li><strong>表现良好:</strong> 各项指标均在合理范围内，继续保持当前策略</li>")

        return "\n".join(recommendations)

    def create_comparison_chart(self,
                               agent_metrics: List[PerformanceMetrics],
                               labels: List[str],
                               output_path: str = None) -> str:
        """
        创建多策略比较图表

        Args:
            agent_metrics: 多个Agent的指标
            labels: 标签列表
            output_path: 输出路径

        Returns:
            图表文件路径
        """
        if not output_path:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = f"agent_comparison_chart_{timestamp}.png"

        # 设置中文字体
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Arial Unicode MS']
        plt.rcParams['axes.unicode_minus'] = False

        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(15, 10))

        # 收益指标
        returns = [m.total_return * 100 for m in agent_metrics]
        ax1.bar(labels, returns, color=['skyblue' if x >= 0 else 'salmon' for x in returns])
        ax1.set_title('总收益率 (%)')
        ax1.set_ylabel('收益率 (%)')
        ax1.tick_params(axis='x', rotation=45)

        # 风险指标
        sharpe_ratios = [m.sharpe_ratio for m in agent_metrics]
        ax2.bar(labels, sharpe_ratios, color='lightgreen')
        ax2.set_title('夏普比率')
        ax2.set_ylabel('夏普比率')
        ax2.tick_params(axis='x', rotation=45)

        # 胜率
        win_rates = [m.win_rate for m in agent_metrics]
        ax3.bar(labels, win_rates, color='gold')
        ax3.set_title('胜率 (%)')
        ax3.set_ylabel('胜率 (%)')
        ax3.tick_params(axis='x', rotation=45)

        # 最大回撤
        max_drawdowns = [m.max_drawdown * 100 for m in agent_metrics]
        ax4.bar(labels, max_drawdowns, color='coral')
        ax4.set_title('最大回撤 (%)')
        ax4.set_ylabel('最大回撤 (%)')
        ax4.tick_params(axis='x', rotation=45)

        plt.tight_layout()
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()

        self.logger.info(f"📊 比较图表已生成: {output_path}")
        return output_path


class LiveTestingFramework:
    """
    实盘测试框架

    提供从回测到实盘的平滑过渡，支持：
    - 逐步增加仓位
    - 实时监控
    - 自动停止机制
    - 性能追踪
    """

    def __init__(self, paper_engine, live_engine=None):
        """
        初始化实盘测试框架

        Args:
            paper_engine: 虚拟交易引擎
            live_engine: 实盘交易引擎（可选）
        """
        self.paper_engine = paper_engine
        self.live_engine = live_engine
        self.test_stages = []
        self.monitoring_active = False

    def create_test_plan(self,
                        initial_capital: float = 1000,
                        max_capital: float = 10000,
                        stages: int = 5) -> List[Dict[str, Any]]:
        """
        创建测试计划

        Args:
            initial_capital: 初始测试资金
            max_capital: 最大测试资金
            stages: 测试阶段数

        Returns:
            测试计划
        """
        plan = []

        for stage in range(stages):
            capital = initial_capital * (2 ** stage)
            capital = min(capital, max_capital)

            stage_plan = {
                'stage': stage + 1,
                'capital': capital,
                'max_drawdown_limit': 0.05 + (stage * 0.02),  # 逐步放宽回撤限制
                'max_position_size': 0.1 + (stage * 0.1),  # 逐步增加仓位
                'min_trades': 10 + (stage * 5),  # 最低交易次数
                'evaluation_period_days': 30,
                'success_criteria': {
                    'min_return': 0.02,  # 2% 最低收益
                    'max_drawdown': 0.08,  # 8% 最大回撤
                    'min_win_rate': 45,  # 45% 最低胜率
                    'min_sharpe': 0.5  # 0.5 最低夏普比率
                }
            }

            plan.append(stage_plan)

        self.test_stages = plan
        return plan

    async def run_stage_test(self,
                           stage: int,
                           strategy_func,
                           market_data: pd.DataFrame,
                           symbol: str) -> Dict[str, Any]:
        """
        运行阶段测试

        Args:
            stage: 阶段编号
            strategy_func: 策略函数
            market_data: 市场数据
            symbol: 交易对

        Returns:
            测试结果
        """
        if stage > len(self.test_stages):
            raise ValueError(f"无效的阶段编号: {stage}")

        stage_config = self.test_stages[stage - 1]

        logger.info(f"🏁 开始阶段 {stage} 测试")
        logger.info(f"💰 测试资金: ${stage_config['capital']}")
        logger.info(f"📊 最大回撤限制: {stage_config['max_drawdown_limit'] * 100}%")

        # 初始化测试环境
        test_engine = PaperTradingEngine(
            initial_balance=stage_config['capital'],
            max_leverage=1.0  # 实盘测试通常不使用杠杆
        )

        # 运行回测
        backtest_engine = BacktestEngine(test_engine)
        results = await backtest_engine.run_backtest(
            strategy_func,
            market_data,
            symbol
        )

        # 评估结果
        evaluator = AgentPerformanceEvaluator()
        metrics = evaluator.evaluate_from_paper_trading(
            test_engine.trade_history,
            []  # 简化处理，实际应该传入账户历史
        )

        # 检查是否通过测试
        success = self._evaluate_stage_success(metrics, stage_config)

        test_result = {
            'stage': stage,
            'config': stage_config,
            'metrics': metrics.to_dict(),
            'success': success,
            'recommendation': '继续下一阶段' if success else '需要优化策略'
        }

        logger.info(f"✅ 阶段 {stage} 测试完成")
        logger.info(f"📈 收益率: {metrics.total_return * 100:.2f}%")
        logger.info(f"⚠️ 最大回撤: {metrics.max_drawdown * 100:.2f}%")
        logger.info(f"🎯 是否通过: {'是' if success else '否'}")

        return test_result

    def _evaluate_stage_success(self,
                               metrics: PerformanceMetrics,
                               config: Dict[str, Any]) -> bool:
        """评估阶段测试是否成功"""
        criteria = config['success_criteria']

        checks = [
            metrics.total_return >= criteria['min_return'],
            metrics.max_drawdown <= criteria['max_drawdown'],
            metrics.win_rate >= criteria['min_win_rate'],
            metrics.sharpe_ratio >= criteria['min_sharpe'],
            metrics.total_trades >= config['min_trades']
        ]

        return all(checks)

    async def start_live_monitoring(self,
                                   strategy_func,
                                   check_interval: int = 60) -> None:
        """
        开始实盘监控

        Args:
            strategy_func: 策略函数
            check_interval: 检查间隔（秒）
        """
        self.monitoring_active = True
        logger.info("🔍 开始实盘监控...")

        while self.monitoring_active:
            try:
                # 检查当前状态
                await self._check_live_status(strategy_func)

                # 等待下次检查
                await asyncio.sleep(check_interval)

            except Exception as e:
                logger.error(f"监控过程中出错: {e}")
                await asyncio.sleep(check_interval)

    async def _check_live_status(self, strategy_func):
        """检查实盘状态"""
        # 这里应该集成实盘交易接口
        # 简化实现，仅记录状态

        current_time = datetime.now()
        logger.info(f"📊 {current_time.strftime('%H:%M:%S')} - 系统运行正常")

        # 可以在这里添加：
        # - 检查持仓状态
        # - 验证策略信号
        # - 发送警报
        # - 自动调整参数

    def stop_monitoring(self):
        """停止监控"""
        self.monitoring_active = False
        logger.info("⏹️ 实盘监控已停止")


# 使用示例
async def example_evaluation():
    """评估示例"""
    from app.simulation.paper_trading import PaperTradingEngine, BacktestEngine

    # 创建虚拟交易引擎
    engine = PaperTradingEngine(initial_balance=10000)

    # 模拟一些交易历史
    engine.create_order('BTCUSDT', 'buy', 0.1, 'market')
    engine.execute_order('order_1')

    # 创建评估器
    evaluator = AgentPerformanceEvaluator()

    # 评估表现
    metrics = evaluator.evaluate_from_paper_trading(
        engine.trade_history,
        []  # 账户历史
    )

    # 生成报告
    report_path = evaluator.generate_performance_report(metrics)

    print(f"📊 评估报告已生成: {report_path}")
    print(f"总收益率: {metrics.total_return * 100:.2f}%")
    print(f"夏普比率: {metrics.sharpe_ratio:.2f}")


if __name__ == "__main__":
    asyncio.run(example_evaluation())
