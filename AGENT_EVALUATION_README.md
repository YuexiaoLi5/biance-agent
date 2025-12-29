# 🤖 Agent 评估系统

使用真实的加密货币数据集对您的交易Agent进行全面评估的完整解决方案。

## 🚀 快速开始

### 1. 环境设置

```bash
# 激活虚拟环境
venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
```

### 2. 下载数据集

```bash
# 下载Kaggle加密货币数据集
python data/download_kaggle_crypto.py

# 或指定特定数据集
python data/download_kaggle_crypto.py --dataset market_data
```

### 3. 运行Agent评估

```bash
# 完整评估
python evaluate_kaggle_dataset.py

# 自定义参数
python evaluate_kaggle_dataset.py \
    --dataset market_data \
    --start-date 2023-01-01 \
    --end-date 2024-01-01 \
    --capital 50000
```

### 4. 查看结果

评估完成后会生成：
- 📊 **HTML性能报告**: 详细的图表和指标分析
- 📈 **JSON交易记录**: 完整的交易历史
- 📋 **控制台输出**: 关键指标总结

## 📊 核心功能

### ✅ 全面的性能指标
- **收益指标**: 总收益率、年化收益率、Alpha
- **风险指标**: 波动率、最大回撤、夏普比率、索提诺比率
- **交易指标**: 胜率、盈利因子、交易统计
- **基准比较**: Beta、相关性、跟踪误差

### ✅ 虚拟交易环境
- 真实的手续费和滑点模拟
- 完整的订单管理系统
- 持仓和资金管理
- 实时风险监控

### ✅ 实盘测试模拟
- 渐进式资金投入策略
- 多阶段测试验证
- 自动风险控制
- 停止损失机制

### ✅ 专业评估框架
- 统计显著性检验
- 基准表现比较
- 风险调整收益分析
- 详细的HTML报告

## 📁 文件结构

```
├── data/
│   └── download_kaggle_crypto.py          # Kaggle数据集下载器
├── app/
│   ├── simulation/
│   │   └── paper_trading.py               # 虚拟交易引擎
│   └── evaluation/
│       └── agent_performance_evaluator.py # 性能评估器
├── evaluate_kaggle_dataset.py             # 主要评估脚本
├── live_agent_testing.py                  # 实盘测试系统
├── demo_agent_evaluation.py               # 演示脚本
├── KAGGLE_AGENT_EVALUATION_GUIDE.md       # 详细使用指南
└── AGENT_EVALUATION_README.md             # 本文件
```

## 🎯 使用场景

### 1. 策略开发验证
```bash
# 快速验证新策略
python evaluate_kaggle_dataset.py --dataset price_history --capital 10000
```

### 2. 回测分析
```bash
# 长期回测分析
python evaluate_kaggle_dataset.py \
    --start-date 2020-01-01 \
    --end-date 2024-12-31 \
    --capital 100000
```

### 3. 风险评估
```bash
# 包含实盘测试模拟
python evaluate_kaggle_dataset.py --live-test --stages 5
```

### 4. 实测准备
```bash
# 实盘测试环境
python live_agent_testing.py --demo
```

## 📈 示例输出

```
🤖 Agent评估完成！
📊 关键指标:
   总收益率: 24.50%
   年化收益率: 18.30%
   夏普比率: 1.85
   胜率: 62.40%
   最大回撤: 8.20%
   总交易次数: 47

📄 详细报告: kaggle_agent_evaluation_20241228_143052.html
📈 交易记录: kaggle_trading_results_20241228_143052.json
```

## 🔧 高级配置

### 自定义评估指标

```python
from app.evaluation.agent_performance_evaluator import AgentPerformanceEvaluator

# 创建自定义评估器
evaluator = AgentPerformanceEvaluator(risk_free_rate=0.03)

# 评估结果
metrics = evaluator.evaluate_from_paper_trading(trade_history, account_history)
```

### 自定义交易策略

```python
async def my_strategy(market_state, engine):
    """自定义交易策略"""
    signals = []

    # 你的策略逻辑
    if market_state['close'] > market_state.get('MA20', 0):
        signals.append({
            'symbol': 'BTCUSDT',
            'side': 'buy',
            'quantity': 0.1,
            'order_type': 'market'
        })

    return signals
```

### 集成实盘交易

要连接真实交易接口，修改 `live_agent_testing.py` 中的市场数据获取部分。

## 📊 支持的数据集

| 数据集 | 大小 | 时间范围 | 特点 |
|--------|------|----------|------|
| price_history | ~50MB | 2015-2024 | 完整价格历史 |
| market_data | ~100MB | 2018-2024 | 含技术指标 |
| analysis_data | ~30MB | 2020-2024 | 分析专用 |

## ⚠️ 注意事项

- **数据质量**: 使用高质量的历史数据进行评估
- **样本大小**: 确保有足够的交易样本（建议>30笔）
- **时间范围**: 选择具有代表性的历史时期
- **资金规模**: 从小资金开始，逐步增加
- **风险控制**: 始终设置止损和风险限制

## 🆘 故障排除

### 常见问题

**Q: 数据集下载失败**
A: 设置Kaggle API密钥或手动下载数据集

**Q: 评估结果不稳定**
A: 增加测试周期，确保样本足够大

**Q: 内存不足**
A: 减少测试时间范围或增加系统内存

**Q: Agent决策错误**
A: 检查Agent配置和观察状态构建

## 📚 相关文档

- [详细使用指南](KAGGLE_AGENT_EVALUATION_GUIDE.md) - 完整的使用说明
- [系统文档](SYSTEM_DOCUMENTATION.md) - 技术架构说明
- [示例策略](example_strategy.py) - 参考策略实现

## 🤝 贡献

欢迎提交问题和改进建议！

## 📄 许可证

本项目仅用于教育和研究目的。
