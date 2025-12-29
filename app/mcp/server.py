from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, List, Optional, Sequence

from mcp import Tool, types
from mcp.server import Server
from mcp.server.stdio import stdio_server

from ..market.watcher import MarketWatcher
from ..config import settings
from ..agent.planner import Planner
from ..tools.tool_registry import ToolRegistry

logger = logging.getLogger(__name__)


class R1MCPServer:
    """使用 DeepSeek R1 的智能 MCP 服务器"""

    def __init__(self):
        self.server = Server("r1-trading-assistant")
        self.market_watcher = MarketWatcher()
        self.tool_registry = ToolRegistry()

        # 延迟初始化推理引擎（按需创建）
        self._planner = None

        # 设置 MCP 处理器
        self._setup_handlers()

    @property
    def planner(self):
        """延迟初始化的 Planner"""
        if self._planner is None:
            # 创建一个简化的 Planner，直接使用我们的 R1 调用函数
            from ..agent.planner import Planner
            self._planner = Planner(self.tool_registry)

            # 替换 LLM 调用方法
            self._planner._call_llm_for_react_step = self._call_r1_reasoning_sync
            self._planner._generate_final_plan_llm = self._call_r1_reasoning_sync

        return self._planner

    def _call_r1_reasoning_sync(self, prompt: str) -> str:
        """同步版本的 R1 推理调用"""
        import asyncio
        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(self._call_r1_reasoning(prompt))
            return result
        finally:
            loop.close()

    def _setup_handlers(self):
        """设置 MCP 协议处理器"""

        @self.server.list_tools()
        async def list_tools() -> List[Tool]:
            """列出所有可用工具"""
            tools = []

            # R1 驱动的智能分析工具
            analysis_tools = self._get_analysis_tools()
            tools.extend(analysis_tools)

            # 市场数据工具
            market_tools = self._get_market_tools()
            tools.extend(market_tools)

            # 推理决策工具
            reasoning_tools = self._get_reasoning_tools()
            tools.extend(reasoning_tools)

            return tools

        @self.server.call_tool()
        async def call_tool(name: str, arguments: Dict[str, Any]) -> List[types.TextContent]:
            """调用工具"""
            try:
                result = await self._call_r1_tool(name, arguments)
                return [types.TextContent(
                    type="text",
                    text=json.dumps(result, ensure_ascii=False, indent=2)
                )]
            except Exception as e:
                logger.error(f"工具调用失败 {name}: {e}")
                return [types.TextContent(
                    type="text",
                    text=json.dumps({
                        "success": False,
                        "error": str(e)
                    }, ensure_ascii=False)
                )]

        @self.server.list_resources()
        async def list_resources() -> List[types.Resource]:
            """列出可用资源"""
            resources = []

            # 市场分析资源
            for symbol in settings.symbols:
                resources.append(types.Resource(
                    uri=f"analysis://{symbol}/comprehensive",
                    name=f"{symbol} 综合分析",
                    description=f"使用 R1 进行 {symbol} 的全面市场分析",
                    mime_type="application/json"
                ))

            # 推理轨迹资源
            resources.append(types.Resource(
                uri="reasoning://current/trace",
                name="当前推理轨迹",
                description="查看 R1 当前的推理过程",
                mime_type="application/json"
            ))

            return resources

        @self.server.read_resource()
        async def read_resource(uri: str) -> str:
            """读取资源"""
            try:
                if uri.startswith("analysis://"):
                    return await self._read_analysis_resource(uri)
                elif uri.startswith("reasoning://"):
                    return await self._read_reasoning_resource(uri)
                else:
                    raise ValueError(f"未知资源类型: {uri}")
            except Exception as e:
                logger.error(f"读取资源失败 {uri}: {e}")
                return json.dumps({
                    "success": False,
                    "error": str(e)
                }, ensure_ascii=False)

    def _get_analysis_tools(self) -> List[Tool]:
        """获取分析工具"""
        return [
            Tool(
                name="analyze_market_comprehensive",
                description="使用 R1 进行全面市场分析，包括技术指标、新闻情绪、风险评估",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "symbol": {
                            "type": "string",
                            "description": "交易对符号，如 BTCUSDT",
                            "default": "BTCUSDT"
                        },
                        "include_news": {
                            "type": "boolean",
                            "description": "是否包含新闻分析",
                            "default": True
                        },
                        "depth": {
                            "type": "string",
                            "description": "分析深度: basic, intermediate, deep",
                            "enum": ["basic", "intermediate", "deep"],
                            "default": "intermediate"
                        }
                    }
                }
            ),
            Tool(
                name="predict_market_direction",
                description="使用 R1 预测市场走势，基于多维度分析",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "symbol": {
                            "type": "string",
                            "description": "交易对符号",
                            "default": "BTCUSDT"
                        },
                        "timeframe": {
                            "type": "string",
                            "description": "预测时间范围",
                            "enum": ["1h", "4h", "24h", "7d"],
                            "default": "24h"
                        }
                    },
                    "required": ["symbol"]
                }
            )
        ]

    def _get_market_tools(self) -> List[Tool]:
        """获取市场数据工具"""
        return [
            Tool(
                name="get_market_data_enhanced",
                description="获取增强的市场数据，包括实时价格和技术指标",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "symbol": {
                            "type": "string",
                            "description": "交易对符号",
                            "default": "BTCUSDT"
                        },
                        "indicators": {
                            "type": "array",
                            "description": "需要计算的技术指标",
                            "items": {
                                "type": "string",
                                "enum": ["RSI", "MACD", "BOLL", "KDJ", "SMA", "EMA"]
                            },
                            "default": ["RSI", "MACD"]
                        }
                    }
                }
            )
        ]

    def _get_reasoning_tools(self) -> List[Tool]:
        """获取推理工具"""
        return [
            Tool(
                name="reason_step_by_step",
                description="使用 R1 进行逐步推理分析",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "需要推理的问题"
                        },
                        "context": {
                            "type": "object",
                            "description": "额外的上下文信息"
                        }
                    },
                    "required": ["query"]
                }
            ),
            Tool(
                name="generate_trading_plan",
                description="使用 R1 生成完整的交易计划",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "symbol": {
                            "type": "string",
                            "description": "交易对符号",
                            "default": "BTCUSDT"
                        },
                        "risk_level": {
                            "type": "string",
                            "description": "风险水平",
                            "enum": ["conservative", "moderate", "aggressive"],
                            "default": "moderate"
                        },
                        "max_positions": {
                            "type": "integer",
                            "description": "最大持仓数量",
                            "default": 1
                        }
                    }
                }
            )
        ]

    async def _call_r1_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """调用 R1 驱动的工具"""
        if name == "analyze_market_comprehensive":
            return await self._analyze_market_comprehensive(arguments)
        elif name == "predict_market_direction":
            return await self._predict_market_direction(arguments)
        elif name == "get_market_data_enhanced":
            return await self._get_market_data_enhanced(arguments)
        elif name == "reason_step_by_step":
            return await self._reason_step_by_step(arguments)
        elif name == "generate_trading_plan":
            return await self._generate_trading_plan(arguments)
        else:
            raise ValueError(f"未知工具: {name}")

    async def _analyze_market_comprehensive(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """使用 R1 进行全面市场分析"""
        symbol = arguments.get("symbol", "BTCUSDT")
        include_news = arguments.get("include_news", True)
        depth = arguments.get("depth", "intermediate")

        # 获取市场数据
        market_data = await self._gather_market_data(symbol)

        # 构建 R1 推理提示词
        prompt = self._build_comprehensive_analysis_prompt(symbol, market_data, include_news, depth)

        # 调用 R1 进行推理
        reasoning_result = await self._call_r1_reasoning(prompt)

        return {
            "success": True,
            "symbol": symbol,
            "analysis_type": "comprehensive",
            "depth": depth,
            "market_data": market_data,
            "r1_analysis": reasoning_result,
            "timestamp": asyncio.get_event_loop().time()
        }

    async def _predict_market_direction(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """使用 R1 预测市场走势"""
        symbol = arguments.get("symbol", "BTCUSDT")
        timeframe = arguments.get("timeframe", "24h")

        # 获取历史数据和当前状态
        market_data = await self._gather_market_data(symbol)

        # 构建预测提示词
        prompt = self._build_prediction_prompt(symbol, timeframe, market_data)

        # 调用 R1 进行预测
        prediction_result = await self._call_r1_reasoning(prompt)

        return {
            "success": True,
            "symbol": symbol,
            "timeframe": timeframe,
            "prediction": prediction_result,
            "confidence": self._extract_confidence(prediction_result),
            "timestamp": asyncio.get_event_loop().time()
        }

    async def _get_market_data_enhanced(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """获取增强的市场数据"""
        symbol = arguments.get("symbol", "BTCUSDT")
        indicators = arguments.get("indicators", ["RSI", "MACD"])

        # 获取基础市场数据
        try:
            price = self.market_watcher.get_ticker_price(symbol)
            klines = self.market_watcher.get_klines(symbol, "1h", 100)
        except Exception as e:
            return {"success": False, "error": f"获取市场数据失败: {e}"}

        # 计算技术指标
        calculated_indicators = {}
        if klines and len(klines) > 20:
            closes = [float(k[4]) for k in klines]  # 收盘价

            # 这里可以集成技术指标计算
            # 暂时返回基础数据
            calculated_indicators = {
                "note": "技术指标计算需要集成指标工具",
                "available_indicators": indicators,
                "data_points": len(closes)
            }

        return {
            "success": True,
            "symbol": symbol,
            "price": price,
            "klines_count": len(klines) if klines else 0,
            "indicators": calculated_indicators,
            "timestamp": asyncio.get_event_loop().time()
        }

    async def _reason_step_by_step(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """使用 R1 进行逐步推理"""
        query = arguments.get("query", "")
        context = arguments.get("context", {})

        # 构建推理提示词
        prompt = self._build_reasoning_prompt(query, context)

        # 调用 R1 进行推理
        reasoning_result = await self._call_r1_reasoning(prompt)

        return {
            "success": True,
            "query": query,
            "reasoning_process": reasoning_result,
            "conclusion": self._extract_conclusion(reasoning_result),
            "timestamp": asyncio.get_event_loop().time()
        }

    async def _generate_trading_plan(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """使用 R1 生成交易计划"""
        symbol = arguments.get("symbol", "BTCUSDT")
        risk_level = arguments.get("risk_level", "moderate")
        max_positions = arguments.get("max_positions", 1)

        # 使用现有的 Planner 生成计划（它已经集成了 R1）
        try:
            # 创建观察数据
            observation = await self._gather_market_data(symbol)
            observation["symbol"] = symbol

            # 使用 Planner 的 ReAct 推理
            plan = await self.planner.plan(observation)

            return {
                "success": True,
                "symbol": symbol,
                "risk_level": risk_level,
                "trading_plan": plan.__dict__,
                "generated_by": "DeepSeek R1 via ReAct",
                "timestamp": asyncio.get_event_loop().time()
            }

        except Exception as e:
            return {"success": False, "error": f"生成交易计划失败: {e}"}

    async def _gather_market_data(self, symbol: str) -> Dict[str, Any]:
        """收集市场数据"""
        try:
            price = self.market_watcher.get_ticker_price(symbol)
            return {
                "symbol": symbol,
                "price": price,
                "timestamp": asyncio.get_event_loop().time()
            }
        except Exception as e:
            return {"symbol": symbol, "error": str(e)}

    async def _call_r1_reasoning(self, prompt: str) -> str:
        """直接调用 DeepSeek R1 API 进行推理"""
        try:
            import httpx

            if not settings.deepseek_api_key:
                return "错误：未配置 DEEPSEEK_API_KEY"

            headers = {
                "Authorization": f"Bearer {settings.deepseek_api_key}",
                "Content-Type": "application/json",
            }

            # 使用配置的模型名，默认 deepseek-r1
            model_name = getattr(settings, 'llm_model', None) or "deepseek-r1"

            body = {
                "model": model_name,
                "messages": [
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.3,
                "max_tokens": 2000,
            }

            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    "https://api.deepseek.com/chat/completions",
                    headers=headers,
                    json=body
                )
                response.raise_for_status()
                data = response.json()

                result = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                return result or "推理完成，但未返回内容"

        except Exception as e:
            logger.error(f"R1 API 调用失败: {e}")
            return f"推理失败: {str(e)}"

    def _build_comprehensive_analysis_prompt(self, symbol: str, market_data: Dict, include_news: bool, depth: str) -> str:
        """构建综合分析提示词"""
        base_info = f"""
请对 {symbol} 进行{depth}深度的市场分析。

市场数据：
- 当前价格: {market_data.get('price', 'N/A')}
- 交易对: {symbol}

"""

        if include_news:
            base_info += """
请考虑以下因素：
1. 技术指标分析
2. 市场情绪评估
3. 新闻事件影响
4. 风险评估
5. 交易建议

请提供详细的分析过程和结论。
"""

        return base_info

    def _build_prediction_prompt(self, symbol: str, timeframe: str, market_data: Dict) -> str:
        """构建预测提示词"""
        return f"""
请预测 {symbol} 在未来 {timeframe} 内的价格走势。

当前市场状况：
- 价格: {market_data.get('price', 'N/A')}

请基于以下方面进行分析：
1. 技术分析
2. 市场趋势
3. 支撑阻力位
4. 成交量分析

请给出具体的预测方向（上涨/下跌/震荡）和置信度。
"""

    def _build_reasoning_prompt(self, query: str, context: Dict) -> str:
        """构建推理提示词"""
        context_str = json.dumps(context, ensure_ascii=False, indent=2) if context else "无额外上下文"

        return f"""
请对以下问题进行逐步推理分析：

问题：{query}

上下文信息：
{context_str}

请按照以下步骤进行推理：
1. 理解问题核心
2. 分析相关因素
3. 考虑不同可能性
4. 得出结论

请详细说明推理过程。
"""

    def _extract_confidence(self, reasoning_result: str) -> float:
        """从推理结果中提取置信度"""
        # 简单的置信度提取逻辑
        if "高度确定" in reasoning_result or "非常有信心" in reasoning_result:
            return 0.9
        elif "比较确定" in reasoning_result or "有信心" in reasoning_result:
            return 0.7
        elif "不太确定" in reasoning_result or "存在风险" in reasoning_result:
            return 0.4
        else:
            return 0.6

    def _extract_conclusion(self, reasoning_result: str) -> str:
        """从推理结果中提取结论"""
        # 简单的结论提取
        lines = reasoning_result.split('\n')
        for line in reversed(lines):
            line = line.strip()
            if line and len(line) > 10 and not line.startswith(('1.', '2.', '3.', '4.', '5.')):
                return line
        return "推理完成，具体结论请查看详细分析"

    async def _read_analysis_resource(self, uri: str) -> str:
        """读取分析资源"""
        # 解析 URI: analysis://BTCUSDT/comprehensive
        parts = uri.replace("analysis://", "").split("/")
        if len(parts) != 2:
            raise ValueError(f"无效的分析资源 URI: {uri}")

        symbol, analysis_type = parts

        if analysis_type == "comprehensive":
            result = await self._analyze_market_comprehensive({"symbol": symbol})
            return json.dumps(result, ensure_ascii=False, indent=2)
        else:
            raise ValueError(f"未知的分析类型: {analysis_type}")

    async def _read_reasoning_resource(self, uri: str) -> str:
        """读取推理资源"""
        if uri == "reasoning://current/trace":
            # 这里可以返回当前的推理轨迹
            return json.dumps({
                "current_reasoning": "暂无活跃推理",
                "available_models": ["deepseek-r1"],
                "last_activity": asyncio.get_event_loop().time()
            }, ensure_ascii=False, indent=2)
        else:
            raise ValueError(f"未知的推理资源: {uri}")

    async def run(self):
        """运行 MCP Server"""
        async with stdio_server() as (read_stream, write_stream):
            await self.server.run(
                read_stream,
                write_stream,
                self.server.create_initialization_options()
            )


# 全局 MCP Server 实例
mcp_server = R1MCPServer()