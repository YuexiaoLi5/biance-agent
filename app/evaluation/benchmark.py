from __future__ import annotations

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from abc import ABC, abstractmethod
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class BenchmarkStrategy(ABC):
    """基准策略抽象基类"""

    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description

    @abstractmethod
    def run_backtest(
        self,
        data: pd.DataFrame,
        initial_balance: float = 10000.0
    ) -> Dict[str, Any]:
        """
        运行回测

        Args:
            data: 历史数据 DataFrame，包含 open, high, low, close, volume 列
            initial_balance: 初始资金

        Returns:
            包含 equity_curve, trades, metrics 等信息的字典
        """
        pass


class BuyAndHoldStrategy(BenchmarkStrategy):
    """买入持有策略"""

    def __init__(self):
        super().__init__(
            name="Buy and Hold",
            description="买入并持有策略，在开始时买入，一直持有到结束"
        )

    def run_backtest(
        self,
        data: pd.DataFrame,
        initial_balance: float = 10000.0
    ) -> Dict[str, Any]:
        """执行买入持有策略"""
        try:
            if data.empty:
                raise ValueError("数据为空")

            # 获取第一天和最后一天的价格
            first_price = data['close'].iloc[0]
            last_price = data['close'].iloc[-1]

            # 计算购买数量（使用90%的资金）
            quantity = (initial_balance * 0.9) / first_price

            # 权益曲线
            equity_curve = []
            for price in data['close']:
                equity = quantity * price
                equity_curve.append(equity)

            # 交易记录
            trades = [{
                "type": "BUY",
                "price": first_price,
                "quantity": quantity,
                "timestamp": data.index[0],
                "return": 0.0  # 买入时没有收益
            }]

            # 如果还有剩余资金，算作现金
            cash = initial_balance * 0.1
            equity_curve = [e + cash for e in equity_curve]

            return {
                "strategy_name": self.name,
                "initial_balance": initial_balance,
                "final_equity": equity_curve[-1],
                "equity_curve": equity_curve,
                "trades": trades,
                "total_return": (equity_curve[-1] - initial_balance) / initial_balance * 100,
                "data_points": len(equity_curve)
            }

        except Exception as e:
            logger.error(f"买入持有策略回测失败: {e}")
            raise


class MovingAverageStrategy(BenchmarkStrategy):
    """移动平均线策略"""

    def __init__(self, short_period: int = 10, long_period: int = 30):
        super().__init__(
            name=f"MA({short_period},{long_period})",
            description=f"{short_period}日和{long_period}日移动平均线交叉策略"
        )
        self.short_period = short_period
        self.long_period = long_period

    def run_backtest(
        self,
        data: pd.DataFrame,
        initial_balance: float = 10000.0
    ) -> Dict[str, Any]:
        """执行移动平均线策略"""
        try:
            if len(data) < self.long_period:
                raise ValueError(f"数据不足，至少需要{self.long_period}个数据点")

            # 计算移动平均线
            data = data.copy()
            data['MA_short'] = data['close'].rolling(window=self.short_period).mean()
            data['MA_long'] = data['close'].rolling(window=self.long_period).mean()

            # 生成交易信号
            data['signal'] = 0
            data.loc[data['MA_short'] > data['MA_long'], 'signal'] = 1  # 买入信号
            data.loc[data['MA_short'] < data['MA_long'], 'signal'] = -1  # 卖出信号

            # 执行交易
            balance = initial_balance
            position = 0.0
            trades = []
            equity_curve = []

            for i, row in data.iterrows():
                if pd.isna(row['MA_long']):
                    # 还没有足够数据计算长周期MA
                    current_equity = balance
                else:
                    current_price = row['close']

                    # 检查交易信号
                    if row['signal'] == 1 and position == 0:
                        # 买入信号
                        quantity = balance * 0.9 / current_price
                        if quantity > 0:
                            position = quantity
                            balance -= quantity * current_price
                            trades.append({
                                "type": "BUY",
                                "price": current_price,
                                "quantity": quantity,
                                "timestamp": i,
                                "return": 0.0
                            })

                    elif row['signal'] == -1 and position > 0:
                        # 卖出信号
                        balance += position * current_price
                        trades.append({
                            "type": "SELL",
                            "price": current_price,
                            "quantity": position,
                            "timestamp": i,
                            "return": (current_price - trades[-1]["price"]) / trades[-1]["price"] * 100
                        })
                        position = 0.0

                    current_equity = balance + (position * current_price if position > 0 else 0)

                equity_curve.append(current_equity)

            return {
                "strategy_name": self.name,
                "initial_balance": initial_balance,
                "final_equity": equity_curve[-1],
                "equity_curve": equity_curve,
                "trades": trades,
                "total_return": (equity_curve[-1] - initial_balance) / initial_balance * 100,
                "data_points": len(equity_curve),
                "parameters": {
                    "short_period": self.short_period,
                    "long_period": self.long_period
                }
            }

        except Exception as e:
            logger.error(f"移动平均线策略回测失败: {e}")
            raise


class RSIStrategy(BenchmarkStrategy):
    """RSI策略"""

    def __init__(self, period: int = 14, oversold: int = 30, overbought: int = 70):
        super().__init__(
            name=f"RSI({period})",
            description=f"RSI指标策略，超卖{oversold}买入，超买{overbought}卖出"
        )
        self.period = period
        self.oversold = oversold
        self.overbought = overbought

    def run_backtest(
        self,
        data: pd.DataFrame,
        initial_balance: float = 10000.0
    ) -> Dict[str, Any]:
        """执行RSI策略"""
        try:
            if len(data) < self.period:
                raise ValueError(f"数据不足，至少需要{self.period}个数据点")

            # 计算RSI
            data = data.copy()
            delta = data['close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=self.period).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=self.period).mean()
            rs = gain / loss
            data['RSI'] = 100 - (100 / (1 + rs))

            # 执行交易
            balance = initial_balance
            position = 0.0
            trades = []
            equity_curve = []

            for i, row in data.iterrows():
                if pd.isna(row['RSI']):
                    current_equity = balance
                else:
                    current_price = row['close']

                    # RSI策略信号
                    if row['RSI'] < self.oversold and position == 0:
                        # 买入信号（RSI超卖）
                        quantity = balance * 0.9 / current_price
                        if quantity > 0:
                            position = quantity
                            balance -= quantity * current_price
                            trades.append({
                                "type": "BUY",
                                "price": current_price,
                                "quantity": quantity,
                                "timestamp": i,
                                "rsi": row['RSI'],
                                "return": 0.0
                            })

                    elif row['RSI'] > self.overbought and position > 0:
                        # 卖出信号（RSI超买）
                        balance += position * current_price
                        buy_trade = next((t for t in reversed(trades) if t["type"] == "BUY"), None)
                        ret = 0.0
                        if buy_trade:
                            ret = (current_price - buy_trade["price"]) / buy_trade["price"] * 100

                        trades.append({
                            "type": "SELL",
                            "price": current_price,
                            "quantity": position,
                            "timestamp": i,
                            "rsi": row['RSI'],
                            "return": ret
                        })
                        position = 0.0

                    current_equity = balance + (position * current_price if position > 0 else 0)

                equity_curve.append(current_equity)

            return {
                "strategy_name": self.name,
                "initial_balance": initial_balance,
                "final_equity": equity_curve[-1],
                "equity_curve": equity_curve,
                "trades": trades,
                "total_return": (equity_curve[-1] - initial_balance) / initial_balance * 100,
                "data_points": len(equity_curve),
                "parameters": {
                    "period": self.period,
                    "oversold": self.oversold,
                    "overbought": self.overbought
                }
            }

        except Exception as e:
            logger.error(f"RSI策略回测失败: {e}")
            raise


class BenchmarkFactory:
    """基准策略工厂"""

    @staticmethod
    def create_benchmark(benchmark_type: str, **kwargs) -> BenchmarkStrategy:
        """创建基准策略"""
        benchmarks = {
            'buy_and_hold': BuyAndHoldStrategy,
            'ma_crossover': MovingAverageStrategy,
            'rsi': RSIStrategy
        }

        if benchmark_type not in benchmarks:
            raise ValueError(f"不支持的基准策略类型: {benchmark_type}")

        return benchmarks[benchmark_type](**kwargs)

    @staticmethod
    def get_available_benchmarks() -> List[str]:
        """获取所有可用的基准策略"""
        return ['buy_and_hold', 'ma_crossover', 'rsi']

    @staticmethod
    def create_common_benchmarks() -> List[BenchmarkStrategy]:
        """创建常用的基准策略组合"""
        return [
            BuyAndHoldStrategy(),
            MovingAverageStrategy(short_period=5, long_period=20),
            MovingAverageStrategy(short_period=10, long_period=30),
            RSIStrategy(period=14, oversold=30, overbought=70),
            RSIStrategy(period=21, oversold=25, overbought=75)
        ]
