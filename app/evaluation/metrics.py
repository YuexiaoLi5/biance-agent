from __future__ import annotations

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


@dataclass
class PerformanceMetrics:
    """绩效指标结果"""

    # 基础指标
    total_return: float  # 总收益率 (%)
    annualized_return: float  # 年化收益率 (%)
    volatility: float  # 波动率 (%)

    # 风险指标
    max_drawdown: float  # 最大回撤 (%)
    sharpe_ratio: float  # 夏普比率
    sortino_ratio: float  # 索蒂诺比率
    calmar_ratio: float  # 卡尔玛比率

    # 交易指标
    total_trades: int  # 总交易次数
    win_rate: float  # 胜率 (%)
    profit_factor: float  # 盈利因子
    avg_win: float  # 平均盈利
    avg_loss: float  # 平均亏损
    largest_win: float  # 最大盈利
    largest_loss: float  # 最大亏损

    # 时间指标
    total_days: int  # 总天数
    trading_days: int  # 交易天数
    exposure_time: float  # 持仓时间 (%)

    # 其他指标
    alpha: Optional[float] = None  # 阿尔法
    beta: Optional[float] = None  # 贝塔
    information_ratio: Optional[float] = None  # 信息比率
    downside_deviation: Optional[float] = None  # 下行波动率

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'total_return': round(self.total_return, 2),
            'annualized_return': round(self.annualized_return, 2),
            'volatility': round(self.volatility, 2),
            'max_drawdown': round(self.max_drawdown, 2),
            'sharpe_ratio': round(self.sharpe_ratio, 4),
            'sortino_ratio': round(self.sortino_ratio, 4),
            'calmar_ratio': round(self.calmar_ratio, 4),
            'total_trades': self.total_trades,
            'win_rate': round(self.win_rate, 2),
            'profit_factor': round(self.profit_factor, 4),
            'avg_win': round(self.avg_win, 4),
            'avg_loss': round(self.avg_loss, 4),
            'largest_win': round(self.largest_win, 4),
            'largest_loss': round(self.largest_loss, 4),
            'total_days': self.total_days,
            'trading_days': self.trading_days,
            'exposure_time': round(self.exposure_time, 2),
            'alpha': round(self.alpha, 4) if self.alpha else None,
            'beta': round(self.beta, 4) if self.beta else None,
            'information_ratio': round(self.information_ratio, 4) if self.information_ratio else None,
            'downside_deviation': round(self.downside_deviation, 2) if self.downside_deviation else None
        }


class MetricsCalculator:
    """绩效指标计算器"""

    @staticmethod
    def calculate_metrics(
        equity_curve: List[float],
        trades: List[Dict[str, Any]],
        benchmark_returns: Optional[List[float]] = None,
        risk_free_rate: float = 0.02
    ) -> PerformanceMetrics:
        """
        计算完整的绩效指标

        Args:
            equity_curve: 权益曲线
            trades: 交易记录列表
            benchmark_returns: 基准收益率（可选）
            risk_free_rate: 无风险利率（默认2%）
        """
        try:
            # 基础数据验证
            if len(equity_curve) < 2:
                raise ValueError("权益曲线数据不足")

            equity_array = np.array(equity_curve)
            returns = np.diff(equity_array) / equity_array[:-1]  # 计算收益率

            # 基础指标
            total_return = (equity_array[-1] - equity_array[0]) / equity_array[0] * 100
            total_days = len(equity_array) - 1  # 假设每天一个数据点
            annualized_return = MetricsCalculator._annualize_return(total_return, total_days)

            volatility = np.std(returns) * np.sqrt(252) * 100  # 年化波动率

            # 风险指标
            max_drawdown = MetricsCalculator._calculate_max_drawdown(equity_array)
            sharpe_ratio = MetricsCalculator._calculate_sharpe_ratio(returns, risk_free_rate)
            sortino_ratio = MetricsCalculator._calculate_sortino_ratio(returns, risk_free_rate)
            calmar_ratio = annualized_return / max_drawdown if max_drawdown > 0 else 0

            # 交易指标
            total_trades = len(trades)
            if trades:
                trade_returns = [trade.get('return', 0) for trade in trades]
                win_trades = [r for r in trade_returns if r > 0]
                loss_trades = [r for r in trade_returns if r < 0]

                win_rate = len(win_trades) / len(trade_returns) * 100 if trade_returns else 0
                avg_win = np.mean(win_trades) if win_trades else 0
                avg_loss = abs(np.mean(loss_trades)) if loss_trades else 0
                profit_factor = sum(win_trades) / abs(sum(loss_trades)) if loss_trades and sum(loss_trades) != 0 else float('inf')
                largest_win = max(win_trades) if win_trades else 0
                largest_loss = abs(min(loss_trades)) if loss_trades else 0
            else:
                win_rate = avg_win = avg_loss = profit_factor = largest_win = largest_loss = 0

            # 时间指标
            trading_days = len([r for r in returns if abs(r) > 0.0001])  # 有交易变动的天数
            exposure_time = trading_days / total_days * 100 if total_days > 0 else 0

            # 高级风险指标
            alpha, beta, information_ratio = None, None, None
            if benchmark_returns:
                alpha, beta = MetricsCalculator._calculate_alpha_beta(returns, benchmark_returns, risk_free_rate)
                information_ratio = alpha / np.std(returns - benchmark_returns) * np.sqrt(252) if len(returns) == len(benchmark_returns) else None

            downside_deviation = MetricsCalculator._calculate_downside_deviation(returns, risk_free_rate)

            return PerformanceMetrics(
                total_return=total_return,
                annualized_return=annualized_return,
                volatility=volatility,
                max_drawdown=max_drawdown,
                sharpe_ratio=sharpe_ratio,
                sortino_ratio=sortino_ratio,
                calmar_ratio=calmar_ratio,
                total_trades=total_trades,
                win_rate=win_rate,
                profit_factor=profit_factor,
                avg_win=avg_win,
                avg_loss=avg_loss,
                largest_win=largest_win,
                largest_loss=largest_loss,
                total_days=total_days,
                trading_days=trading_days,
                exposure_time=exposure_time,
                alpha=alpha,
                beta=beta,
                information_ratio=information_ratio,
                downside_deviation=downside_deviation
            )

        except Exception as e:
            logger.error(f"计算绩效指标失败: {e}")
            raise

    @staticmethod
    def _annualize_return(total_return: float, total_days: int) -> float:
        """计算年化收益率"""
        if total_days <= 0:
            return 0.0

        years = total_days / 365.0
        if years <= 0:
            return 0.0

        return ((1 + total_return / 100) ** (1 / years) - 1) * 100

    @staticmethod
    def _calculate_max_drawdown(equity_curve: np.ndarray) -> float:
        """计算最大回撤"""
        peak = equity_curve[0]
        max_drawdown = 0.0

        for value in equity_curve:
            if value > peak:
                peak = value
            drawdown = (peak - value) / peak * 100
            max_drawdown = max(max_drawdown, drawdown)

        return max_drawdown

    @staticmethod
    def _calculate_sharpe_ratio(returns: np.ndarray, risk_free_rate: float) -> float:
        """计算夏普比率"""
        excess_returns = returns - risk_free_rate / 252  # 日化无风险利率
        if len(excess_returns) == 0 or np.std(excess_returns) == 0:
            return 0.0

        return np.mean(excess_returns) / np.std(excess_returns) * np.sqrt(252)

    @staticmethod
    def _calculate_sortino_ratio(returns: np.ndarray, risk_free_rate: float) -> float:
        """计算索蒂诺比率"""
        excess_returns = returns - risk_free_rate / 252
        downside_returns = excess_returns[excess_returns < 0]

        if len(downside_returns) == 0 or np.std(downside_returns) == 0:
            return 0.0

        return np.mean(excess_returns) / np.std(downside_returns) * np.sqrt(252)

    @staticmethod
    def _calculate_alpha_beta(
        strategy_returns: np.ndarray,
        benchmark_returns: np.ndarray,
        risk_free_rate: float
    ) -> Tuple[float, float]:
        """计算阿尔法和贝塔"""
        if len(strategy_returns) != len(benchmark_returns):
            return 0.0, 1.0

        # 超额收益
        excess_strategy = strategy_returns - risk_free_rate / 252
        excess_benchmark = benchmark_returns - risk_free_rate / 252

        # 计算协方差和方差
        covariance = np.cov(excess_strategy, excess_benchmark)[0, 1]
        variance = np.var(excess_benchmark)

        if variance == 0:
            return np.mean(excess_strategy), 1.0

        beta = covariance / variance
        alpha = np.mean(excess_strategy) - beta * np.mean(excess_benchmark)

        return alpha, beta

    @staticmethod
    def _calculate_downside_deviation(returns: np.ndarray, risk_free_rate: float) -> float:
        """计算下行波动率"""
        excess_returns = returns - risk_free_rate / 252
        downside_returns = excess_returns[excess_returns < 0]

        if len(downside_returns) == 0:
            return 0.0

        return np.std(downside_returns) * np.sqrt(252)

    @staticmethod
    def generate_report(metrics: PerformanceMetrics, strategy_name: str = "Strategy") -> str:
        """生成绩效报告"""
        report = f"""
# {strategy_name} 绩效报告

## 📊 基础指标
- 总收益率: {metrics.total_return:.2f}%
- 年化收益率: {metrics.annualized_return:.2f}%
- 波动率: {metrics.volatility:.2f}%

## ⚠️ 风险指标
- 最大回撤: {metrics.max_drawdown:.2f}%
- 夏普比率: {metrics.sharpe_ratio:.4f}
- 索蒂诺比率: {metrics.sortino_ratio:.4f}
- 卡尔玛比率: {metrics.calmar_ratio:.4f}

## 💼 交易指标
- 总交易次数: {metrics.total_trades}
- 胜率: {metrics.win_rate:.2f}%
- 盈利因子: {metrics.profit_factor:.4f}
- 平均盈利: {metrics.avg_win:.4f}
- 平均亏损: {metrics.avg_loss:.4f}
- 最大盈利: {metrics.largest_win:.4f}
- 最大亏损: {metrics.largest_loss:.4f}

## ⏰ 时间指标
- 总天数: {metrics.total_days}
- 交易天数: {metrics.trading_days}
- 持仓时间: {metrics.exposure_time:.2f}%

## 📈 高级指标
"""

        if metrics.alpha is not None:
            report += f"- 阿尔法: {metrics.alpha:.4f}\n"
        if metrics.beta is not None:
            report += f"- 贝塔: {metrics.beta:.4f}\n"
        if metrics.information_ratio is not None:
            report += f"- 信息比率: {metrics.information_ratio:.4f}\n"
        if metrics.downside_deviation is not None:
            report += f"- 下行波动率: {metrics.downside_deviation:.2f}%\n"

        return report
