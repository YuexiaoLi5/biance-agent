# Binance AI 交易系统 - DeepSeek R1 MCP 服务器

基于 DeepSeek R1 推理引擎的智能交易分析系统。

## 🚀 快速开始

### 1. 环境配置

确保您的 `.env` 文件包含以下配置：

```bash
# DeepSeek R1 配置
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=your_deepseek_api_key
LLM_MODEL=deepseek-r1

# 交易对配置
SYMBOLS=BTCUSDT,ETHUSDT,BNBUSDT
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 启动 R1 MCP 服务器

```bash
python mcp_server.py
```

## 🛠️ 核心功能

### R1 驱动的智能分析工具

| 工具名称 | 功能描述 | 使用示例 |
|---------|---------|---------|
| `analyze_market_comprehensive` | 深度市场分析 | `{"symbol": "BTCUSDT", "depth": "deep"}` |
| `predict_market_direction` | 走势预测 | `{"symbol": "BTCUSDT", "timeframe": "24h"}` |
| `generate_trading_plan` | 交易计划生成 | `{"symbol": "BTCUSDT", "risk_level": "moderate"}` |
| `reason_step_by_step` | 逐步推理分析 | `{"query": "BTC价格分析"}` |
| `get_market_data_enhanced` | 增强市场数据 | `{"symbol": "BTCUSDT", "indicators": ["RSI"]}` |

## 💻 编程调用示例

```python
import asyncio
from app.mcp.server import mcp_server

async def trading_analysis():
    """使用 R1 进行智能交易分析"""

    # 1. 全面市场分析
    analysis = await mcp_server._call_r1_tool("analyze_market_comprehensive", {
        "symbol": "BTCUSDT",
        "depth": "deep"
    })
    print("R1 分析:", analysis.get("r1_analysis"))

    # 2. 走势预测
    prediction = await mcp_server._call_r1_tool("predict_market_direction", {
        "symbol": "BTCUSDT",
        "timeframe": "24h"
    })
    print("预测:", prediction.get("prediction"))

    # 3. 交易计划生成
    plan = await mcp_server._call_r1_tool("generate_trading_plan", {
        "symbol": "BTCUSDT",
        "risk_level": "moderate"
    })
    print("计划信心度:", plan.get("trading_plan", {}).get("confidence"))

# 运行分析
asyncio.run(trading_analysis())
```

## 🏗️ 系统架构

```
应用程序 → R1 MCP Server → DeepSeek R1 API → 智能分析结果
```

- **直接调用**：无中间层，直接使用您的 R1 API
- **标准化接口**：通过 MCP 协议提供服务
- **异步处理**：高性能的异步推理调用
- **模块化设计**：可轻松集成到现有系统中

## 📋 API 参考

### 工具调用格式

```python
result = await mcp_server._call_r1_tool(tool_name, parameters)
```

返回格式：
```json
{
  "success": true,
  "data": {...},
  "timestamp": 1234567890
}
```

## 🔧 高级配置

### 自定义推理参数

```python
# 调整推理深度
analysis = await mcp_server._call_r1_tool("analyze_market_comprehensive", {
    "symbol": "BTCUSDT",
    "depth": "deep",  # basic, intermediate, deep
    "include_news": false  # 专注技术分析
})
```

### 批量分析

```python
async def batch_analyze(symbols):
    results = {}
    for symbol in symbols:
        result = await mcp_server._call_r1_tool("analyze_market_comprehensive", {
            "symbol": symbol,
            "depth": "basic"
        })
        results[symbol] = result
    return results
```

## 🧪 测试

运行完整功能测试：

```bash
python test_mcp.py
```

## 📚 文档

- [系统架构文档](SYSTEM_DOCUMENTATION.md)
- [MCP 协议](https://modelcontextprotocol.io/)
- [DeepSeek R1 API](https://platform.deepseek.com/)

## ⚠️ 注意事项

- 确保 `DEEPSEEK_API_KEY` 配置正确
- R1 模型推理消耗 tokens，请注意 API 调用频率
- 建议在测试环境先验证功能

## 🤝 贡献

欢迎提交 Issue 和 Pull Request 改进系统。

---

**版本**: v1.0.0-r1
**最后更新**: 2024-01-15