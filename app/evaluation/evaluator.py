from __future__ import annotations

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Union
from datetime import datetime, timedelta
import asyncio
import logging
from pathlib import Path
import json

from .data_providers import DataProvider, DataProviderFactory
from .metrics import MetricsCalculator, PerformanceMetrics
from .benchmark import BenchmarkStrategy, BenchmarkFactory

logger = logging.getLogger(__name__)


class StrategyEvaluator:
    """
    交易策略评估器

    提供全面的策略评估功能：
    - 历史回测
    - 绩效指标计算
    - 风险分析
    - 基准比较
    - 统计验证
    """

    def __init__(
        self,
        data_provider: Optional[DataProvider] = None,
        risk_free_rate: float = 0.02,
        transaction_cost: float = 0.001  # 0.1% 交易成本
    ):
        """
        初始化评估器

        Args:
            data_provider: 数据提供商
            risk_free_rate: 无风险利率（年化）
            transaction_cost: 交易成本（每次交易的百分比）
        """
        self.data_provider = data_provider
        self.risk_free_rate = risk_free_rate
        self.transaction_cost = transaction_cost

    async def evaluate_strategy(
        self,
        strategy_func: callable,
        symbol: str,
        start_date: str,
        end_date: str,
        initial_balance: float = 10000.0,
        strategy_params: Optional[Dict[str, Any]] = None,
        compare_benchmarks: bool = True
    ) -> Dict[str, Any]:
        """
        评估交易策略

        Args:
            strategy_func: 策略函数，接受(data, balance, params)参数
            symbol: 交易对符号
            start_date: 开始日期
            end_date: 结束日期
            initial_balance: 初始资金
            strategy_params: 策略参数
            compare_benchmarks: 是否比较基准策略

        Returns:
            包含策略绩效、基准比较等信息的字典
        """
        try:
            # 获取历史数据
            data = await self.data_provider.get_historical_data(
                symbol, start_date, end_date
            )

            if data.empty:
                raise ValueError(f"没有找到 {symbol} 在 {start_date} 到 {end_date} 的数据")

            # 运行策略回测
            strategy_result = await self._run_strategy_backtest(
                strategy_func, data, initial_balance, strategy_params or {}
            )

            # 计算绩效指标
            metrics = MetricsCalculator.calculate_metrics(
                strategy_result['equity_curve'],
                strategy_result['trades'],
                risk_free_rate=self.risk_free_rate
            )

            result = {
                "symbol": symbol,
                "start_date": start_date,
                "end_date": end_date,
                "strategy_name": strategy_result.get("strategy_name", "Custom Strategy"),
                "initial_balance": initial_balance,
                "final_equity": strategy_result["final_equity"],
                "total_return": strategy_result["total_return"],
                "metrics": metrics.to_dict(),
                "equity_curve": strategy_result["equity_curve"],
                "trades": strategy_result["trades"],
                "data_points": len(data),
                "evaluation_timestamp": datetime.now().isoformat()
            }

            # 比较基准策略
            if compare_benchmarks:
                benchmark_results = await self._evaluate_benchmarks(
                    data, initial_balance, symbol
                )
                result["benchmark_comparison"] = benchmark_results

            return result

        except Exception as e:
            logger.error(f"策略评估失败: {e}")
            raise

    async def evaluate_from_file(
        self,
        strategy_file: str,
        symbol: str,
        start_date: str,
        end_date: str,
        **kwargs
    ) -> Dict[str, Any]:
        """
        从文件加载并评估策略

        Args:
            strategy_file: 策略文件路径
            symbol: 交易对
            start_date: 开始日期
            end_date: 结束日期
            **kwargs: 其他评估参数
        """
        try:
            # 动态加载策略
            import importlib.util

            spec = importlib.util.spec_from_file_location("strategy", strategy_file)
            strategy_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(strategy_module)

            if not hasattr(strategy_module, 'run_strategy'):
                raise ValueError("策略文件必须包含 run_strategy 函数")

            strategy_func = strategy_module.run_strategy

            return await self.evaluate_strategy(
                strategy_func, symbol, start_date, end_date, **kwargs
            )

        except Exception as e:
            logger.error(f"加载策略文件失败: {e}")
            raise

    async def evaluate_agent_decisions(
        self,
        agent_trades: List[Dict[str, Any]],
        symbol: str,
        start_date: str,
        end_date: str,
        initial_balance: float = 10000.0
    ) -> Dict[str, Any]:
        """
        评估Agent的交易决策

        Args:
            agent_trades: Agent的交易记录
            symbol: 交易对
            start_date: 开始日期
            end_date: 结束日期
            initial_balance: 初始资金
        """
        try:
            # 获取基准价格数据
            data = await self.data_provider.get_historical_data(
                symbol, start_date, end_date
            )

            # 模拟执行Agent的交易决策
            balance = initial_balance
            position = 0.0
            equity_curve = [initial_balance]
            executed_trades = []

            for trade in agent_trades:
                trade_time = pd.Timestamp(trade['timestamp'])

                # 找到最接近的K线数据
                closest_idx = data.index.get_indexer([trade_time], method='nearest')[0]
                if closest_idx >= 0:
                    price = data.iloc[closest_idx]['close']

                    if trade['action'].upper() == 'BUY' and position == 0:
                        # 买入
                        quantity = (balance * trade.get('amount', 0.1)) / price  # 使用指定金额比例
                        if quantity > 0:
                            position = quantity
                            balance -= quantity * price
                            executed_trades.append({
                                "type": "BUY",
                                "price": price,
                                "quantity": quantity,
                                "timestamp": trade_time,
                                "return": 0.0
                            })

                    elif trade['action'].upper() == 'SELL' and position > 0:
                        # 卖出
                        balance += position * price
                        # 计算收益率
                        buy_trade = next((t for t in reversed(executed_trades) if t["type"] == "BUY"), None)
                        ret = 0.0
                        if buy_trade:
                            ret = (price - buy_trade["price"]) / buy_trade["price"] * 100

                        executed_trades.append({
                            "type": "SELL",
                            "price": price,
                            "quantity": position,
                            "timestamp": trade_time,
                            "return": ret
                        })
                        position = 0.0

                    # 更新权益曲线
                    current_equity = balance + (position * price if position > 0 else 0)
                    equity_curve.append(current_equity)

            # 计算绩效指标
            metrics = MetricsCalculator.calculate_metrics(
                equity_curve, executed_trades, risk_free_rate=self.risk_free_rate
            )

            return {
                "symbol": symbol,
                "start_date": start_date,
                "end_date": end_date,
                "strategy_name": "Agent Decisions",
                "initial_balance": initial_balance,
                "final_equity": equity_curve[-1],
                "total_return": (equity_curve[-1] - initial_balance) / initial_balance * 100,
                "metrics": metrics.to_dict(),
                "equity_curve": equity_curve,
                "trades": executed_trades,
                "data_points": len(data),
                "agent_trades_count": len(agent_trades),
                "executed_trades_count": len(executed_trades)
            }

        except Exception as e:
            logger.error(f"Agent决策评估失败: {e}")
            raise

    async def _run_strategy_backtest(
        self,
        strategy_func: callable,
        data: pd.DataFrame,
        initial_balance: float,
        strategy_params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """运行策略回测"""
        try:
            # 调用策略函数
            result = await strategy_func(data, initial_balance, strategy_params)

            # 验证结果格式
            required_keys = ['equity_curve', 'trades', 'final_equity']
            for key in required_keys:
                if key not in result:
                    raise ValueError(f"策略结果缺少必要字段: {key}")

            return result

        except Exception as e:
            logger.error(f"策略回测失败: {e}")
            raise

    async def _evaluate_benchmarks(
        self,
        data: pd.DataFrame,
        initial_balance: float,
        symbol: str
    ) -> List[Dict[str, Any]]:
        """评估基准策略"""
        benchmarks = BenchmarkFactory.create_common_benchmarks()
        results = []

        for benchmark in benchmarks:
            try:
                benchmark_result = benchmark.run_backtest(data, initial_balance)

                # 计算绩效指标
                metrics = MetricsCalculator.calculate_metrics(
                    benchmark_result['equity_curve'],
                    benchmark_result.get('trades', []),
                    risk_free_rate=self.risk_free_rate
                )

                results.append({
                    "strategy_name": benchmark.name,
                    "description": benchmark.description,
                    "total_return": benchmark_result["total_return"],
                    "final_equity": benchmark_result["final_equity"],
                    "metrics": metrics.to_dict(),
                    "parameters": benchmark_result.get("parameters", {})
                })

            except Exception as e:
                logger.warning(f"基准策略 {benchmark.name} 评估失败: {e}")
                continue

        return results

    def save_evaluation_report(
        self,
        evaluation_result: Dict[str, Any],
        output_file: str
    ) -> None:
        """保存评估报告"""
        try:
            # 创建输出目录
            output_path = Path(output_file)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # 保存为JSON格式
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(evaluation_result, f, indent=2, ensure_ascii=False)

            logger.info(f"评估报告已保存到: {output_file}")

        except Exception as e:
            logger.error(f"保存评估报告失败: {e}")
            raise

    def generate_comparison_report(
        self,
        strategy_results: List[Dict[str, Any]],
        output_file: Optional[str] = None
    ) -> str:
        """生成策略比较报告"""
        try:
            report = "# 策略比较报告\n\n"
            report += f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"

            # 创建比较表格
            headers = ["策略名称", "总收益率(%)", "年化收益率(%)", "最大回撤(%)",
                      "夏普比率", "胜率(%)", "总交易次数"]

            report += "## 📊 绩效比较\n\n"
            report += "| " + " | ".join(headers) + " |\n"
            report += "|" + "|".join(["---"] * len(headers)) + "|\n"

            for result in strategy_results:
                metrics = result.get("metrics", {})
                row = [
                    result.get("strategy_name", "Unknown"),
                    f"{metrics.get('total_return', 0) * 100:.2f}",
                    f"{metrics.get('annual_return', 0) * 100:.2f}",
                    f"{metrics.get('max_drawdown', 0) * 100:.2f}",
                    f"{metrics.get('sharpe_ratio', 0):.4f}",
                    f"{metrics.get('win_rate', 0):.1f}",
                    str(result.get("total_trades", 0))
                ]
                report += "| " + " | ".join(row) + " |\n"

            # 生成详细分析
            report += "\n## 📈 详细分析\n\n"

            for result in strategy_results:
                metrics = result.get("metrics", {})
                report += f"### {result.get('strategy_name', 'Unknown')}\n\n"
                report += f"- **总收益率**: {metrics.get('total_return', 0):.2f}%\n"
                report += f"- **年化收益率**: {metrics.get('annualized_return', 0):.2f}%\n"
                report += f"- **波动率**: {metrics.get('volatility', 0):.2f}%\n"
                report += f"- **最大回撤**: {metrics.get('max_drawdown', 0):.2f}%\n"
                report += f"- **夏普比率**: {metrics.get('sharpe_ratio', 0):.4f}\n"
                report += f"- **胜率**: {metrics.get('win_rate', 0):.1f}%\n"
                report += f"- **盈利因子**: {metrics.get('profit_factor', 0):.4f}\n\n"

            # 保存文件（如果指定）
            if output_file:
                output_path = Path(output_file)
                output_path.parent.mkdir(parents=True, exist_ok=True)

                with open(output_file, 'w', encoding='utf-8') as f:
                    f.write(report)

                logger.info(f"比较报告已保存到: {output_file}")

            return report

        except Exception as e:
            logger.error(f"生成比较报告失败: {e}")
            raise


# 便捷函数
async def evaluate_strategy_quick(
    strategy_func: callable,
    symbol: str,
    start_date: str,
    end_date: str,
    data_provider_type: str = "binance",
    **kwargs
) -> Dict[str, Any]:
    """
    快速评估策略的便捷函数

    Args:
        strategy_func: 策略函数
        symbol: 交易对
        start_date: 开始日期
        end_date: 结束日期
        data_provider_type: 数据提供商类型
        **kwargs: 其他评估参数
    """
    try:
        # 创建数据提供商
        data_provider = DataProviderFactory.create_provider(data_provider_type)

        # 创建评估器
        evaluator = StrategyEvaluator(data_provider=data_provider)

        # 执行评估
        result = await evaluator.evaluate_strategy(
            strategy_func, symbol, start_date, end_date, **kwargs
        )

        return result

    except Exception as e:
        logger.error(f"快速评估失败: {e}")
        raise


async def evaluate_from_public_dataset(
    strategy_func: callable,
    dataset_name: str,
    **kwargs
) -> Dict[str, Any]:
    """
    使用公开数据集评估策略

    支持的数据集：
    - yahoo: Yahoo Finance 加密货币数据
    - kaggle_crypto: Kaggle 加密货币数据集
    - csv: 本地CSV文件
    """
    try:
        # 根据数据集类型创建提供商
        if dataset_name == "yahoo":
            data_provider = DataProviderFactory.create_provider("yahoo")
        elif dataset_name == "kaggle_crypto":
            data_provider = DataProviderFactory.create_provider("kaggle", dataset_path="data/kaggle_crypto")
        else:
            raise ValueError(f"不支持的数据集: {dataset_name}")

        evaluator = StrategyEvaluator(data_provider=data_provider)

        return await evaluator.evaluate_strategy(strategy_func, **kwargs)

    except Exception as e:
        logger.error(f"公开数据集评估失败: {e}")
        raise
