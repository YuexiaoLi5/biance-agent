# 交易策略评估框架

一个完整的量化交易策略评估和验证系统，支持多种数据源、全面的绩效指标计算、基准策略比较和统计验证。

## 📋 功能特性

### ✅ 核心功能
- **多数据源支持**：Binance、Yahoo Finance、Kaggle数据集、CSV文件
- **全面绩效指标**：20+个量化指标，包括夏普比率、最大回撤、信息比率等
- **基准策略比较**：内置多种基准策略（买入持有、移动平均线、RSI等）
- **风险分析**：VaR计算、下行波动率、多维度风险评估
- **统计验证**：显著性检验、稳健性测试、过拟合检测

### ✅ 数据源支持
- **Binance API**：实时加密货币数据
- **Yahoo Finance**：美股和加密货币历史数据
- **Kaggle数据集**：专业量化数据集
- **本地CSV**：自定义历史数据

### ✅ 评估维度
- **收益率分析**：总收益率、年化收益率、月度收益分布
- **风险度量**：波动率、最大回撤、VaR、CVaR
- **交易统计**：胜率、盈亏比、平均持仓时间、交易频率
- **市场风险**：贝塔系数、信息比率、跟踪误差

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 基本评估示例

```python
import asyncio
from app.evaluation.evaluator import evaluate_strategy_quick

# 简单的趋势策略
async def my_strategy(data, initial_balance, params):
    balance = initial_balance
    position = 0.0
    trades = []
    equity_curve = []

    for i, row in data.iterrows():
        current_price = row['close']

        # 简单的买入持有策略（仅用于演示）
        if i == 0:  # 第一天买入
            quantity = balance * 0.9 / current_price
            position = quantity
            balance -= quantity * current_price
            trades.append({
                "type": "BUY",
                "price": current_price,
                "quantity": quantity,
                "timestamp": i,
                "return": 0.0
            })

        current_equity = balance + (position * current_price if position > 0 else 0)
        equity_curve.append(current_equity)

    return {
        "strategy_name": "Simple Buy & Hold",
        "initial_balance": initial_balance,
        "final_equity": equity_curve[-1],
        "equity_curve": equity_curve,
        "trades": trades,
        "total_return": (equity_curve[-1] - initial_balance) / initial_balance * 100
    }

# 运行评估
result = asyncio.run(evaluate_strategy_quick(
    my_strategy,
    symbol="BTCUSDT",
    start_date="2024-01-01",
    end_date="2024-01-15",
    data_provider_type="binance"
))

print(f"总收益率: {result['total_return']:.2f}%")
print(f"夏普比率: {result['metrics']['sharpe_ratio']:.4f}")
print(f"最大回撤: {result['metrics']['max_drawdown']:.2f}%")
```

### 3. 使用示例策略

```python
from app.evaluation.evaluator import evaluate_from_file

# 评估已实现的策略
result = asyncio.run(evaluate_from_file(
    strategy_file="example_strategy.py",
    symbol="BTCUSDT",
    start_date="2024-01-01",
    end_date="2024-01-15"
))

# 生成详细报告
from app.evaluation.metrics import MetricsCalculator
report = MetricsCalculator.generate_report(result['metrics'], result['strategy_name'])
print(report)
```

### 4. 运行完整示例

```bash
python evaluate_strategy_example.py
```

## 📊 绩效指标详解

### 基础指标
- **总收益率**：策略的总百分比收益
- **年化收益率**：考虑时间因素的年化收益
- **波动率**：收益的标准差（年化）

### 风险指标
- **最大回撤**：策略的最大峰谷差值
- **夏普比率**：单位风险的超额收益
- **索蒂诺比率**：下行风险调整收益
- **卡尔玛比率**：单位最大回撤的年化收益

### 交易指标
- **胜率**：盈利交易占总交易的比例
- **盈亏比**：平均盈利与平均亏损的比率
- **盈利因子**：总盈利与总亏损的比率
- **平均持仓时间**：持仓的平均时间

### 高级指标
- **阿尔法**：超额收益（相对于基准）
- **贝塔**：市场敏感度
- **信息比率**：主动收益的波动率
- **下行波动率**：负收益的标准差

## 🌐 数据源使用指南

### Binance 数据
```python
from app.evaluation.data_providers import BinanceDataProvider

provider = BinanceDataProvider()
data = await provider.get_historical_data(
    symbol="BTCUSDT",
    start_date="2024-01-01",
    end_date="2024-01-15",
    interval="1h"
)
```

### Yahoo Finance 数据
```python
from app.evaluation.data_providers import YahooDataProvider

provider = YahooDataProvider()
data = await provider.get_historical_data(
    symbol="BTC-USD",  # 注意格式
    start_date="2023-01-01",
    end_date="2023-12-31"
)
```

### Kaggle 数据集
```python
from app.evaluation.data_providers import KaggleCryptoDataset

provider = KaggleCryptoDataset(dataset_path="data/kaggle_crypto")
data = await provider.get_historical_data(
    symbol="BTC",
    start_date="2020-01-01",
    end_date="2023-12-31"
)
```

## ⚖️ 基准策略比较

### 内置基准策略
- **买入持有**：Buy and Hold - 最简单的基准策略
- **移动平均线**：MA Crossover - 经典技术策略
- **RSI策略**：RSI Oscillator - 超买超卖策略

### 使用基准比较
```python
from app.evaluation.evaluator import StrategyEvaluator
from app.evaluation.data_providers import DataProviderFactory

evaluator = StrategyEvaluator(
    data_provider=DataProviderFactory.create_provider("binance")
)

result = await evaluator.evaluate_strategy(
    my_strategy,
    symbol="BTCUSDT",
    start_date="2024-01-01",
    end_date="2024-01-15",
    compare_benchmarks=True  # 启用基准比较
)

# 查看基准比较结果
for benchmark in result['benchmark_comparison']:
    print(f"{benchmark['strategy_name']}: {benchmark['total_return']:.2f}%")
```

## 🤖 Agent 决策评估

### 评估交易 Agent 的决策质量

```python
from app.evaluation.evaluator import StrategyEvaluator

# Agent 的交易记录
agent_trades = [
    {
        "action": "BUY",
        "amount": 0.1,
        "timestamp": "2024-01-10T10:00:00Z"
    },
    {
        "action": "SELL",
        "timestamp": "2024-01-12T15:00:00Z"
    }
]

evaluator = StrategyEvaluator()
result = await evaluator.evaluate_agent_decisions(
    agent_trades,
    symbol="BTCUSDT",
    start_date="2024-01-01",
    end_date="2024-01-20"
)

print(f"Agent 决策胜率: {result['metrics']['win_rate']:.1f}%")
print(f"平均收益率: {result['total_return']:.2f}%")
```

## 📈 策略优化

### 参数优化
```python
# 多参数组合测试
param_combinations = [
    {"rsi_period": 14, "ma_short": 5, "ma_long": 20},
    {"rsi_period": 21, "ma_short": 10, "ma_long": 30},
    {"rsi_period": 14, "ma_short": 15, "ma_long": 40}
]

best_result = None
best_score = -float('inf')

for params in param_combinations:
    result = await evaluator.evaluate_strategy(
        rsi_ma_strategy,
        symbol="BTCUSDT",
        start_date="2024-01-01",
        end_date="2024-01-15",
        strategy_params=params
    )

    # 使用夏普比率作为评分标准
    score = result['metrics']['sharpe_ratio']
    if score > best_score:
        best_score = score
        best_result = result
        best_params = params

print(f"最优参数: {best_params}")
print(f"最优夏普比率: {best_score:.4f}")
```

## 📊 报告生成

### 保存评估报告
```python
# 保存为 JSON
evaluator.save_evaluation_report(result, "reports/strategy_evaluation_2024.json")

# 生成比较报告
comparison_report = evaluator.generate_comparison_report(
    [strategy1_result, strategy2_result, benchmark_result],
    "reports/strategy_comparison_2024.md"
)
```

## 🔬 统计验证

### 过拟合检测
```python
# 使用不同时间段验证
train_result = await evaluator.evaluate_strategy(
    strategy, "BTCUSDT", "2023-01-01", "2023-12-31"
)

test_result = await evaluator.evaluate_strategy(
    strategy, "BTCUSDT", "2024-01-01", "2024-06-30"
)

# 检查训练集和测试集的性能差异
performance_gap = train_result['total_return'] - test_result['total_return']
if performance_gap > 20:  # 差距过大可能存在过拟合
    print("⚠️  可能存在过拟合风险")
```

### 稳健性测试
```python
# 多市场测试
markets = ["BTCUSDT", "ETHUSDT", "BNBUSDT"]
results = []

for market in markets:
    result = await evaluator.evaluate_strategy(strategy, market, start_date, end_date)
    results.append(result)

# 计算跨市场平均表现
avg_return = np.mean([r['total_return'] for r in results])
return_std = np.std([r['total_return'] for r in results])

print(f"跨市场平均收益率: {avg_return:.2f}% ± {return_std:.2f}%")
```

## 🎯 最佳实践

### 1. 数据质量检查
- 验证数据完整性
- 检查异常值和缺失数据
- 确保时间序列连续性

### 2. 策略评估流程
1. **初步评估**：基本绩效指标
2. **风险分析**：回撤和波动率分析
3. **基准比较**：与市场基准比较
4. **稳健性测试**：多市场、多时间段测试
5. **参数优化**：基于目标指标优化参数

### 3. 绩效指标解读
- **夏普比率 > 1.5**：优秀风险调整收益
- **最大回撤 < 20%**：可接受的回撤水平
- **胜率 > 55%**：高于随机水平的盈利概率
- **年化收益率 > 基准**：具有超额收益潜力

## 📚 扩展开发

### 添加新的数据提供商
```python
from app.evaluation.data_providers import DataProvider

class CustomDataProvider(DataProvider):
    async def get_historical_data(self, symbol, start_date, end_date, interval="1d"):
        # 实现自定义数据获取逻辑
        pass
```

### 添加新的基准策略
```python
from app.evaluation.benchmark import BenchmarkStrategy

class CustomBenchmarkStrategy(BenchmarkStrategy):
    async def run_backtest(self, data, initial_balance):
        # 实现自定义基准策略
        pass
```

### 添加新的绩效指标
```python
from app.evaluation.metrics import MetricsCalculator

def calculate_custom_metric(equity_curve, trades):
    # 实现自定义指标计算
    pass
```

## 🔗 相关资源

- [QuantConnect](https://www.quantconnect.com/) - 量化交易平台
- [Backtrader](https://www.backtrader.com/) - Python 回测框架
- [PyPortfolioOpt](https://github.com/robertmartin8/PyPortfolioOpt) - 投资组合优化
- [Kaggle Datasets](https://www.kaggle.com/datasets) - 量化交易数据集

## 📄 许可证

本项目仅用于教育和研究目的，请遵守当地法律法规。
