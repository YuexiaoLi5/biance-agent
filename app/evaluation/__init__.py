"""
交易策略评估框架

提供全面的交易策略评估功能，包括：
- 历史回测
- 绩效指标计算
- 风险分析
- 基准比较
- 统计验证
"""

from .evaluator import StrategyEvaluator
from .metrics import PerformanceMetrics
from .data_providers import DataProvider, BinanceDataProvider, YahooDataProvider, CSVDataProvider
from .benchmark import BenchmarkStrategy, BuyAndHoldStrategy, MovingAverageStrategy

__all__ = [
    'StrategyEvaluator',
    'PerformanceMetrics',
    'DataProvider',
    'BinanceDataProvider',
    'YahooDataProvider',
    'CSVDataProvider',
    'BenchmarkStrategy',
    'BuyAndHoldStrategy',
    'MovingAverageStrategy'
]
