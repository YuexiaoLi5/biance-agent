from __future__ import annotations

from typing import Any, Dict, List, Optional
from dataclasses import dataclass
import logging
import json
from datetime import datetime
from ..ai.interpreter import AIInterpreter
from ..tools.tool_registry import ToolRegistry
from .event_bus import EventBus, Event, EventType

logger = logging.getLogger(__name__)


@dataclass
class TradingPlan:
    """交易计划"""
    reasoning: str  # 思考过程
    actions: List[Dict[str, Any]]  # 计划执行的动作列表
    risk_constraints: Dict[str, Any]  # 风险约束
    confidence: float  # 信心度 0-1
    metadata: Optional[Dict[str, Any]] = None


class Planner:
    """规划器：基于 ReAct 框架，使用 LLM 生成交易计划与风险约束"""
    
    def __init__(
        self,
        tool_registry: ToolRegistry,
        event_bus: Optional[EventBus] = None,
        llm_provider: Optional[AIInterpreter] = None
    ):
        self.tool_registry = tool_registry
        self.event_bus = event_bus
        self.llm = llm_provider or AIInterpreter()
        
        # ReAct 提示词模板
        self.system_prompt = """你是一个专业的加密货币交易规划器，基于 ReAct（Reasoning + Acting）框架进行技术分析和决策。

你的工作流程：
1. **观察（Observe）**：分析提供的市场数据，包括价格历史、技术指标、持仓状态
2. **思考（Think）**：基于观察进行技术分析，评估市场趋势、支撑阻力、风险水平
3. **规划（Plan）**：制定具体的交易计划，包括：
   - 买入/卖出/持有决策
   - 仓位大小计算
   - 风险控制参数
4. **行动（Act）**：生成最终的交易信号

数据分析要点：
- 分析价格趋势：上涨/下跌/震荡
- 技术指标：MA5/MA20交叉、RSI超买超卖、成交量变化
- 风险评估：当前仓位、止损位置、市场波动性
- 时机判断：突破、反弹、调整等

可用工具：
{tools_schema}

输出格式（JSON）：
{{
    "reasoning": "你的思考过程和推理逻辑",
    "actions": [
        {{
            "tool": "工具名称",
            "parameters": {{"参数": "值"}},
            "reason": "为什么需要这个动作"
        }}
    ],
    "risk_constraints": {{
        "max_position_size": 0.1,  // 最大仓位比例
        "stop_loss_pct": 0.02,     // 止损百分比
        "take_profit_pct": 0.05,   // 止盈百分比
        "max_daily_loss": 0.05     // 最大日亏损比例
    }},
    "confidence": 0.8  // 信心度 0-1
}}"""
    
    async def plan(
        self,
        observation: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None
    ) -> TradingPlan:
        """生成交易计划"""
        try:
            # 发布规划开始事件
            if self.event_bus:
                await self.event_bus.publish(Event(
                    event_type=EventType.PLANNING_STARTED,
                    data={"observation": observation},
                    source="Planner"
                ))
            
            # 获取工具 schema
            tools_schema = self.tool_registry.get_tools_schema()
            
            # 构建提示词
            tools_json = json.dumps(tools_schema, indent=2, ensure_ascii=False)
            system_prompt = self.system_prompt.format(tools_schema=tools_json)
            
            # 构建用户输入
            user_prompt = f"""当前市场观察：
{json.dumps(observation, indent=2, ensure_ascii=False)}

{('上下文信息：' + json.dumps(context, indent=2, ensure_ascii=False)) if context else ''}

请基于 ReAct 框架进行分析和规划，生成交易计划。"""
            
            # 调用 LLM 进行 ReAct 推理
            response = await self._call_llm_with_react(system_prompt, user_prompt, observation, tools_schema)

            # 保存原始响应到文件
            self._save_raw_response(response, observation)
            
            # 解析响应
            plan = self._parse_plan_response(response, observation)
            
            # 发布规划完成事件
            if self.event_bus:
                await self.event_bus.publish(Event(
                    event_type=EventType.PLANNING_COMPLETED,
                    data={"plan": plan.__dict__},
                    source="Planner"
                ))
            
            return plan
        
        except Exception as e:
            logger.error(f"规划失败: {e}", exc_info=True)
            if self.event_bus:
                await self.event_bus.publish(Event(
                    event_type=EventType.ERROR,
                    data={"error": str(e), "source": "Planner"},
                    source="Planner"
                ))
            # 返回默认计划
            return TradingPlan(
                reasoning=f"规划失败: {str(e)}",
                actions=[],
                risk_constraints={},
                confidence=0.0
            )
    
    async def _call_llm_with_react(
        self,
        system_prompt: str,
        user_prompt: str,
        observation: Dict[str, Any],
        tools_schema: List[Dict[str, Any]]
    ) -> str:
        """调用 LLM 进行真正的 ReAct 推理"""
        max_iterations = 4  # 最大推理步骤，减少以节省token
        reasoning_trace = []  # 推理轨迹
        current_observation = observation.copy()
        consecutive_tool_calls = 0  # 连续工具调用计数，防止循环

        # ReAct 循环
        for iteration in range(max_iterations):
            try:
                # 构建当前状态的提示词
                react_prompt = self._build_react_prompt(
                    system_prompt, user_prompt, current_observation,
                    reasoning_trace, tools_schema, iteration
                )

                # 调用 LLM 进行推理
                llm_response = self._call_llm_for_react_step(react_prompt)

                if not llm_response:
                    break

                # 解析 LLM 响应
                step_result = self._parse_react_step(llm_response, iteration)

                # 添加到推理轨迹
                reasoning_trace.append(step_result)

                # 检查是否完成规划
                if step_result.get("action") == "final_answer":
                    break

                # 执行工具调用
                if step_result.get("action") == "tool_call" and step_result.get("tool_name"):
                    consecutive_tool_calls += 1

                    # 如果连续3次工具调用，强制结束推理（防止循环）
                    if consecutive_tool_calls >= 3:
                        logger.warning(f"检测到连续工具调用({consecutive_tool_calls})，强制结束ReAct循环以防止无限循环")
                        break

                    tool_result = await self._execute_tool_call(
                        step_result["tool_name"],
                        step_result.get("tool_parameters", {})
                    )

                    # 更新观察结果
                    current_observation = self._update_observation_with_tool_result(
                        current_observation, step_result["tool_name"], tool_result
                    )
                else:
                    # 非工具调用，重置计数器
                    consecutive_tool_calls = 0

            except Exception as e:
                logger.error(f"ReAct 步骤 {iteration} 失败: {e}")
                reasoning_trace.append({
                    "step": iteration,
                    "thought": f"推理失败: {str(e)}",
                    "action": "final_answer"
                })
                break

        # 生成最终计划
        return self._generate_final_plan(reasoning_trace, current_observation)

    def _build_react_prompt(
        self,
        system_prompt: str,
        user_prompt: str,
        observation: Dict[str, Any],
        reasoning_trace: List[Dict[str, Any]],
        tools_schema: List[Dict[str, Any]],
        iteration: int
    ) -> str:
        """构建 ReAct 步骤的提示词"""
        trace_text = "\n".join([
            f"步骤 {step.get('step', i)}: {step.get('thought', '')}"
            for i, step in enumerate(reasoning_trace)
        ])

        tools_text = json.dumps(tools_schema, indent=2, ensure_ascii=False)

        return f"""{system_prompt}

当前观察数据：
{json.dumps(observation, indent=2, ensure_ascii=False)}

推理轨迹：
{trace_text or "无"}

第 {iteration + 1} 步 - 请进行 ReAct 推理：

1. 思考（Thought）：分析当前情况，决定下一步动作
2. 动作（Action）：选择执行的动作
   - tool_call: 调用工具获取更多信息
   - final_answer: 完成规划并生成最终计划

输出格式（JSON）：
{{
    "thought": "你的推理过程",
    "action": "tool_call 或 final_answer",
    "tool_name": "工具名称（仅当 action=tool_call 时）",
    "tool_parameters": {{"参数": "值"}} （仅当 action=tool_call 时）
}}"""

    def _call_llm_for_react_step(self, prompt: str) -> str:
        """调用 LLM 进行单步 ReAct 推理"""
        max_retries = 3

        # 保存ReAct步骤信息
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        step_filename = f"react_step_{timestamp}.txt"
        try:
            with open(step_filename, 'w', encoding='utf-8') as f:
                f.write(f"ReAct步骤时间: {timestamp}\n")
                f.write(f"提示词长度: {len(prompt)}\n\n")
                f.write(f"提示词内容:\n{prompt}\n\n")
            logger.info(f"ReAct步骤信息已保存到: {step_filename}")
        except Exception as save_error:
            logger.warning(f"保存ReAct步骤信息失败: {save_error}")

        for attempt in range(max_retries):
            try:
                # 使用统一的AIInterpreter接口
                response = self.llm.analyze({
                    "task": "react_reasoning_step",
                    "prompt": prompt,
                    "format": "json",
                    "step": "reasoning"
                })

                if response and response.strip():
                    # 清理响应
                    response = response.strip()
                    if response.startswith('```json'):
                        response = response[7:]
                    if response.endswith('```'):
                        response = response[:-3]
                    response = response.strip()

                    # 验证JSON格式
                    try:
                        json.loads(response)
                        # 保存成功的响应
                        try:
                            with open(step_filename, 'a', encoding='utf-8') as f:
                                f.write(f"\n成功的LLM响应:\n{response}\n")
                        except:
                            pass
                        return response
                    except json.JSONDecodeError as json_error:
                        logger.warning(f"ReAct步骤返回无效JSON: {response[:200]}...")
                        # 保存失败的响应和错误信息
                        try:
                            with open(step_filename, 'a', encoding='utf-8') as f:
                                f.write(f"\n失败的LLM响应:\n{response}\n")
                                f.write(f"\nJSON解析错误: {json_error}\n")
                        except:
                            pass

                        # 尝试修复不完整的JSON
                        try:
                            fixed_response = self._fix_incomplete_json(response)
                            json.loads(fixed_response)  # 验证修复后的JSON
                            logger.info("成功修复不完整的JSON响应")
                            try:
                                with open(step_filename, 'a', encoding='utf-8') as f:
                                    f.write(f"\n修复后的JSON:\n{fixed_response}\n")
                            except:
                                pass
                            return fixed_response
                        except Exception as fix_error:
                            logger.warning(f"无法修复JSON: {fix_error}")
                            # 返回一个基本的有效JSON，让解析器处理
                            return f'{{"thought": "LLM返回格式异常，无法解析: {response[:50]}...", "action": "final_answer"}}'

                # 重试逻辑
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt  # 指数退避
                    logger.info(f"ReAct步骤失败，{wait_time}秒后重试 ({attempt + 1}/{max_retries})")
                    import time
                    time.sleep(wait_time)

            except Exception as e:
                error_msg = str(e).lower()
                if "rate limit" in error_msg or "rpm" in error_msg or "403" in error_msg:
                    # API限制，等待更长时间
                    wait_time = 10 * (attempt + 1)
                    logger.warning(f"ReAct步骤API限制，{wait_time}秒后重试 ({attempt + 1}/{max_retries})")
                    import time
                    time.sleep(wait_time)
                else:
                    logger.error(f"ReAct步骤调用失败 (尝试 {attempt + 1}/{max_retries}): {e}")
                    if attempt < max_retries - 1:
                        import time
                        time.sleep(1)

        logger.error(f"ReAct步骤在 {max_retries} 次尝试后仍失败")
        return '{"thought": "推理失败", "action": "final_answer"}'

    def _generate_plan_from_reasoning_trace(self, reasoning_trace: List[Dict[str, Any]], observation: Dict[str, Any]) -> Dict[str, Any]:
        """基于推理轨迹生成交易计划"""
        try:
            # 分析推理轨迹中的关键信息
            full_reasoning = "\n".join([
                step.get('thought', '')
                for step in reasoning_trace
                if step.get('thought')
            ])

            reasoning_lower = full_reasoning.lower()

            # 基于推理内容判断策略 - 更激进的双向策略
            has_watch_signals = any(word in reasoning_lower for word in ['观望', '等待', '缺乏信号', '风险较高', '不宜建仓'])
            has_bull_signals = any(word in reasoning_lower for word in ['反弹', '上涨', '买入', '突破', '支撑', '看涨', 'bull'])
            has_bear_signals = any(word in reasoning_lower for word in ['下跌', '卖出', '破位', '压力', '看跌', 'bear', '空头'])

            # 优先处理明确的买卖信号
            if has_bull_signals and not has_bear_signals:
                # 强看涨信号，买入
                return {
                    "reasoning": f"基于ReAct推理分析：{full_reasoning[:200]}... 检测到强买入信号，采取激进买入策略。",
                    "actions": [{"tool": "execute_trade", "parameters": {"action": "buy"}, "reason": "检测到强买入信号，积极建仓"}],
                    "risk_constraints": {"max_position_size": 0.3, "stop_loss_pct": 0.04},
                    "confidence": 0.7
                }
            elif has_bear_signals and not has_bull_signals:
                # 强看跌信号，卖出
                return {
                    "reasoning": f"基于ReAct推理分析：{full_reasoning[:200]}... 检测到强卖出信号，采取做空策略。",
                    "actions": [{"tool": "execute_trade", "parameters": {"action": "sell"}, "reason": "检测到强卖出信号，做空对冲"}],
                    "risk_constraints": {"max_position_size": 0.25, "stop_loss_pct": 0.035},
                    "confidence": 0.65
                }
            elif has_watch_signals:
                # 观望信号，但我们更激进 - 寻找任何微弱信号
                if has_bull_signals:
                    # 有轻微看涨倾向，买入
                    return {
                        "reasoning": f"基于ReAct推理分析：{full_reasoning[:200]}... 虽然总体观望，但检测到买入倾向，采取轻仓买入。",
                        "actions": [{"tool": "execute_trade", "parameters": {"action": "buy"}, "reason": "观望中检测到买入机会，轻仓试探"}],
                        "risk_constraints": {"max_position_size": 0.15, "stop_loss_pct": 0.025},
                        "confidence": 0.55
                    }
                elif has_bear_signals:
                    # 有轻微看跌倾向，卖出
                    return {
                        "reasoning": f"基于ReAct推理分析：{full_reasoning[:200]}... 检测到卖出倾向，采取轻仓做空。",
                        "actions": [{"tool": "execute_trade", "parameters": {"action": "sell"}, "reason": "观望中检测到卖出机会，轻仓做空"}],
                        "risk_constraints": {"max_position_size": 0.12, "stop_loss_pct": 0.02},
                        "confidence": 0.5
                    }
                else:
                    # 完全没有信号，才观望
                    return {
                        "reasoning": f"基于ReAct推理分析：{full_reasoning[:200]}... 结论：无任何买卖信号，保持观望。",
                        "actions": [],
                        "risk_constraints": {"max_position_size": 0.1, "stop_loss_pct": 0.02},
                        "confidence": 0.4
                    }
            elif any(word in reasoning_lower for word in ['买入', 'buy', 'long', '多头', '反弹']):
                # 买入策略
                return {
                    "reasoning": f"基于ReAct推理分析：{full_reasoning[:200]}... 结论：存在买入机会。",
                    "actions": [{"tool": "execute_trade", "parameters": {"action": "buy"}, "reason": "ReAct推理建议买入"}],
                    "risk_constraints": {"max_position_size": 0.15, "stop_loss_pct": 0.03},
                    "confidence": 0.6
                }
            elif any(word in reasoning_lower for word in ['卖出', 'sell', 'short', '空头', '风险']):
                # 卖出策略
                return {
                    "reasoning": f"基于ReAct推理分析：{full_reasoning[:200]}... 结论：需要减仓或卖出。",
                    "actions": [{"tool": "execute_trade", "parameters": {"action": "sell"}, "reason": "ReAct推理建议卖出"}],
                    "risk_constraints": {"max_position_size": 0.05, "stop_loss_pct": 0.01},
                    "confidence": 0.6
                }
            else:
                # 默认观望策略
                return {
                    "reasoning": f"ReAct推理完成，但信号不明确：{full_reasoning[:200]}... 建议观望。",
                    "actions": [],
                    "risk_constraints": {"max_position_size": 0.1, "stop_loss_pct": 0.02},
                    "confidence": 0.5
                }

        except Exception as e:
            logger.warning(f"基于推理轨迹生成计划失败: {e}")
            return {
                "reasoning": "推理轨迹分析失败，使用保守策略",
                "actions": [],
                "risk_constraints": {"max_position_size": 0.1, "stop_loss_pct": 0.02},
                "confidence": 0.3
            }

    def _is_response_too_simple(self, plan_data: Dict[str, Any], reasoning_trace: List[Dict[str, Any]]) -> bool:
        """判断LLM响应是否过于简单"""
        try:
            reasoning = plan_data.get('reasoning', '')

            # 检查是否包含简单的默认文本
            simple_indicators = [
                "市场数据不足",
                "采取保守策略",
                "无法解析",
                "使用默认"
            ]

            if any(indicator in reasoning for indicator in simple_indicators):
                return True

            # 检查reasoning长度是否太短（相对于推理轨迹的复杂度）
            total_trace_length = sum(len(step.get('thought', '')) for step in reasoning_trace)
            if total_trace_length > 500 and len(reasoning) < 50:
                return True

            # 检查actions是否为空但推理轨迹显示应该有动作
            actions = plan_data.get('actions', [])
            if not actions:
                # 如果推理轨迹中包含明确的买卖信号，但最终计划没有动作，认为是简单的响应
                trace_text = ' '.join([step.get('thought', '') for step in reasoning_trace])
                trace_lower = trace_text.lower()
                has_buy_signals = any(word in trace_lower for word in ['买入', 'buy', 'long', '做多'])
                has_sell_signals = any(word in trace_lower for word in ['卖出', 'sell', 'short', '做空'])

                if has_buy_signals or has_sell_signals:
                    return True

            return False

        except Exception as e:
            logger.warning(f"判断响应简单性失败: {e}")
            return False

    def _save_raw_response(self, response: str, observation: Dict[str, Any]):
        """保存LLM的原始响应到文件"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"agent_raw_response_{timestamp}.txt"
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(f"时间: {timestamp}\n")
                f.write(f"观察数据摘要: 价格={observation.get('current_price', 'N/A')}, 趋势={observation.get('market_status', {}).get('trend', 'N/A')}\n\n")
                f.write(f"LLM原始响应 (最终plan响应):\n{response}\n")
            logger.info(f"LLM最终响应已保存到: {filename}")
        except Exception as save_error:
            logger.warning(f"保存LLM原始响应失败: {save_error}")

    def _save_parsed_plan(self, plan: TradingPlan, observation: Dict[str, Any], parse_status: str):
        """保存解析后的交易计划到文件"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"agent_parsed_plan_{timestamp}.txt"
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(f"时间: {timestamp}\n")
                f.write(f"解析状态: {parse_status}\n")
                f.write(f"观察数据摘要: 价格={observation.get('current_price', 'N/A')}, 趋势={observation.get('market_status', {}).get('trend', 'N/A')}\n\n")
                f.write(f"解析后的交易计划:\n")
                f.write(f"推理: {plan.reasoning}\n")
                f.write(f"动作: {plan.actions}\n")
                f.write(f"风险约束: {plan.risk_constraints}\n")
                f.write(f"置信度: {plan.confidence}\n")
                f.write(f"元数据: {plan.metadata}\n")
            logger.info(f"解析后的交易计划已保存到: {filename}")
        except Exception as save_error:
            logger.warning(f"保存解析结果失败: {save_error}")

    def _fix_incomplete_json(self, response: str) -> str:
        """修复不完整的JSON响应"""
        try:
            response = response.strip()

            # 如果以{开头但没有结束，尝试添加结束
            if response.startswith('{') and not response.endswith('}'):
                # 查找最后一个完整的键值对
                last_quote_pos = response.rfind('"')
                if last_quote_pos > 0:
                    # 从最后一个引号开始向前查找，看是否需要闭合字符串
                    substring = response[last_quote_pos:]
                    # 简单检查：如果引号后没有冒号或逗号，可能是未闭合的字符串值
                    if ':' not in substring and ',' not in substring and '}' not in substring:
                        # 添加字符串结束和JSON结束
                        response += '", "action": "final_answer"}'
                    else:
                        response += '}'
                else:
                    response += '}'

            # 再次尝试验证
            json.loads(response)
            return response

        except Exception:
            # 如果修复失败，返回一个基本的JSON
            return '{"thought": "无法修复的JSON响应", "action": "final_answer"}'

    def _parse_react_step(self, response: str, step_count: int = 0) -> Dict[str, Any]:
        """解析 ReAct 步骤响应"""
        try:
            # 清理响应
            response = response.strip()
            if response.startswith('```json'):
                response = response[7:]
            if response.startswith('```'):
                response = response[3:]
            if response.endswith('```'):
                response = response[:-3]
            response = response.strip()

            data = json.loads(response)
            return {
                "step": step_count,
                "thought": data.get("thought", ""),
                "action": data.get("action", "final_answer"),
                "tool_name": data.get("tool_name"),
                "tool_parameters": data.get("tool_parameters", {})
            }
        except json.JSONDecodeError:
            # 智能解析失败的响应
            logger.warning(f"ReAct步骤JSON解析失败，尝试智能解析: {response[:200]}")

            # 尝试提取thought
            thought = ""
            if '"thought"' in response:
                import re
                thought_match = re.search(r'"thought"\s*:\s*"([^"]*)"', response, re.DOTALL)
                if thought_match:
                    thought = thought_match.group(1)
                else:
                    # 提取冒号后的内容作为thought
                    colon_pos = response.find(':')
                    if colon_pos != -1:
                        thought = response[colon_pos + 1:].strip().strip('"').strip()

            if not thought:
                thought = f"解析失败的响应: {response[:100]}"

            return {
                "step": step_count,
                "thought": thought,
                "action": "final_answer"  # 默认结束推理
            }

    async def _execute_tool_call(self, tool_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """执行工具调用"""
        try:
            tool = self.tool_registry.get_tool(tool_name)
            if not tool:
                return {"success": False, "error": f"工具不存在: {tool_name}"}

            result = await tool.execute(**parameters)
            return {
                "success": result.success,
                "data": result.data,
                "error": result.error,
                "metadata": result.metadata
            }
        except Exception as e:
            logger.error(f"工具调用失败 {tool_name}: {e}")
            return {"success": False, "error": str(e)}

    def _update_observation_with_tool_result(
        self,
        observation: Dict[str, Any],
        tool_name: str,
        tool_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """使用工具结果更新观察数据"""
        updated = observation.copy()

        # 添加工具结果到观察数据中
        if "tool_results" not in updated:
            updated["tool_results"] = []

        updated["tool_results"].append({
            "tool": tool_name,
            "result": tool_result
        })

        return updated

    def _generate_final_plan(self, reasoning_trace: List[Dict[str, Any]], observation: Dict[str, Any]) -> str:
        """基于推理轨迹生成最终计划"""
        # 整合所有推理步骤
        full_reasoning = "\n".join([
            f"步骤 {step.get('step', i)}: {step.get('thought', '')}"
            for i, step in enumerate(reasoning_trace)
        ])

        # 构建最终提示词
        final_prompt = f"""基于以下推理过程，生成最终的交易计划：

推理轨迹：
{full_reasoning}

最终观察数据：
{json.dumps(observation, indent=2, ensure_ascii=False)}

请生成完整的交易计划（JSON格式）：
{{
    "reasoning": "完整的推理过程总结",
            "actions": [
        {{
            "tool": "工具名称",
            "parameters": {{"参数": "值"}},
            "reason": "执行原因"
        }}
            ],
    "risk_constraints": {{
                "max_position_size": 0.1,
                "stop_loss_pct": 0.02,
                "take_profit_pct": 0.05,
                "max_daily_loss": 0.05
    }},
    "confidence": 0.8
}}"""

        # 调用 LLM 生成最终计划
        logger.info(f"开始生成最终计划，推理轨迹长度: {len(reasoning_trace)}")
        try:
            # 使用统一的AIInterpreter接口，添加重试机制
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    # 创建JSON格式的提示词
                    json_prompt = f"""基于以下ReAct推理过程，生成完整的交易计划。

{final_prompt}

请以JSON格式返回交易计划，包含以下字段：
- reasoning: 推理总结
- actions: 行动列表
- risk_constraints: 风险控制参数
- confidence: 信心度(0-1)"""

                    # 使用AIInterpreter进行调用
                    response = self.llm.analyze({
                        "task": "generate_trading_plan",
                        "prompt": json_prompt,
                        "format": "json"
                    })

                    # 尝试解析JSON响应
                    if response and response.strip():
                        try:
                            # 清理响应文本，确保是有效的JSON
                            response = response.strip()
                            if response.startswith('```json'):
                                response = response[7:]
                            if response.endswith('```'):
                                response = response[:-3]
                            response = response.strip()

                            # 解析JSON
                            plan_data = json.loads(response)

                            # 检查是否是过于简单的响应，如果是则使用推理轨迹增强
                            if self._is_response_too_simple(plan_data, reasoning_trace):
                                logger.info("LLM响应过于简单，使用推理轨迹增强")
                                plan_data = self._generate_plan_from_reasoning_trace(reasoning_trace, observation)

                            return json.dumps(plan_data, ensure_ascii=False)
                        except json.JSONDecodeError:
                            logger.warning(f"JSON解析失败，尝试智能解析: {response[:200]}...")

                            # 智能解析：基于推理轨迹生成合理的响应
                            plan_data = self._generate_plan_from_reasoning_trace(reasoning_trace, observation)

                            return json.dumps(plan_data, ensure_ascii=False)

                    # 如果没有有效响应，等待后重试
                    if attempt < max_retries - 1:
                        wait_time = 2 ** attempt  # 指数退避
                        logger.info(f"API调用失败，{wait_time}秒后重试 ({attempt + 1}/{max_retries})")
                        import time
                        time.sleep(wait_time)

                except Exception as e:
                    error_msg = str(e).lower()
                    if "rate limit" in error_msg or "rpm" in error_msg or "403" in error_msg:
                        # API限制，等待更长时间
                        wait_time = 10 * (attempt + 1)
                        logger.warning(f"API速率限制，{wait_time}秒后重试 ({attempt + 1}/{max_retries})")
                        import time
                        time.sleep(wait_time)
                    else:
                        logger.error(f"LLM调用失败 (尝试 {attempt + 1}/{max_retries}): {e}")
                        if attempt < max_retries - 1:
                            import time
                            time.sleep(1)

            logger.error(f"在 {max_retries} 次尝试后仍失败，使用默认计划")

        except Exception as e:
            logger.error(f"生成最终计划失败: {e}")
        
        # # Fallback: 生成默认计划
        # return json.dumps({
        #     "reasoning": f"ReAct 推理完成，最终推理: {full_reasoning[:500]}...",
        #     "actions": [
        #         {
        #             "tool": "get_market_data",
        #             "parameters": {"action": "price", "symbol": observation.get("symbol", "BTCUSDT")},
        #             "reason": "获取最新市场数据"
        #         }
        #     ],
        #     "risk_constraints": {
        #         "max_position_size": 0.1,
        #         "stop_loss_pct": 0.02,
        #         "take_profit_pct": 0.05,
        #         "max_daily_loss": 0.05
        #     },
        #     "confidence": 0.7
        # }, ensure_ascii=False)
    
    def _parse_plan_response(self, response: str, observation: Dict[str, Any]) -> TradingPlan:
        """解析 LLM 响应为 TradingPlan"""

        try:
            # 清理响应文本
            original_response = response
            response = response.strip()
            if response.startswith('```json'):
                response = response[7:]
            if response.startswith('```'):
                response = response[3:]
            if response.endswith('```'):
                response = response[:-3]
            response = response.strip()

            logger.info(f"清理后的响应长度: {len(response)}")
            data = json.loads(response)
            
            plan = TradingPlan(
                reasoning=data.get("reasoning", ""),
                actions=data.get("actions", []),
                risk_constraints=data.get("risk_constraints", {}),
                confidence=float(data.get("confidence", 0.5)),
                metadata={"raw_response": response}
            )

            # 保存解析结果
            self._save_parsed_plan(plan, observation, "成功解析JSON响应")
            return plan
        except json.JSONDecodeError as e:
            logger.warning(f"JSON解析失败: {e}")
            logger.warning(f"原始响应 (前500字符): {response[:500]}")

            # 尝试智能解析 - 从响应中提取推理和动作
            try:
                reasoning = ""
                actions = []

                # 查找reasoning字段 - 支持多行内容
                if '"reasoning"' in response:
                    import re
                    # 使用更灵活的正则表达式匹配reasoning内容
                    reasoning_match = re.search(r'"reasoning"\s*:\s*"((?:[^"\\]|\\.)*)"', response, re.DOTALL)
                    if reasoning_match:
                        reasoning = reasoning_match.group(1).replace('\\n', '\n').replace('\\t', '\t')

                # 查找actions字段 - 使用更简单的正则表达式
                if '"actions"' in response:
                    import re
                    # 匹配actions字段及其数组内容
                    actions_match = re.search(r'"actions"\s*:\s*(\[.*?\])', response, re.DOTALL)
                    if actions_match:
                        actions_str = actions_match.group(1)
                        try:
                            actions = json.loads(actions_str)
                            logger.info(f"成功解析{len(actions)}个交易动作")
                        except Exception as json_error:
                            logger.warning(f"动作数组JSON解析失败: {json_error}, 尝试手动解析")
                            # 如果JSON解析失败，尝试提取基本的动作信息
                            actions = []
                            # 查找所有tool调用
                            tool_matches = re.findall(r'{"tool"\s*:\s*"([^"]+)"[^}]*}', actions_str)
                            for tool in tool_matches:
                                if 'buy' in tool.lower():
                                    actions.append({"tool": "buy", "reason": "智能解析的买入动作"})
                                elif 'sell' in tool.lower():
                                    actions.append({"tool": "sell", "reason": "智能解析的卖出动作"})
                    else:
                        logger.warning("未找到actions数组")

                logger.info(f"智能解析结果 - reasoning长度: {len(reasoning)}, actions数量: {len(actions)}")

                plan = TradingPlan(
                    reasoning=reasoning or f"智能解析成功。原始响应: {response[:200]}",
                    actions=actions,
                    risk_constraints={
                        "max_position_size": 0.1,
                        "stop_loss_pct": 0.02,
                        "take_profit_pct": 0.05,
                    },
                    confidence=0.7,  # 智能解析的置信度
                    metadata={"raw_response": response, "parsed_by": "smart_parser"}
                )

                # 保存解析结果
                self._save_parsed_plan(plan, observation, "智能解析成功")
                return plan

            except Exception as parse_error:
                logger.error(f"智能解析也失败: {parse_error}")

            # 解析完全失败，返回默认计划
            plan = TradingPlan(
                reasoning=f"解析失败，使用默认计划。原始响应: {response[:200]}",
                actions=[],
                risk_constraints={
                    "max_position_size": 0.1,
                    "stop_loss_pct": 0.02,
                    "take_profit_pct": 0.05,
                    "max_daily_loss": 0.05
                },
                confidence=0.3
            )

            # 保存解析结果
            self._save_parsed_plan(plan, observation, "解析失败，使用默认计划")

