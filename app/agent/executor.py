from __future__ import annotations

from typing import Any, Dict, List, Optional
import logging
from ..tools.tool_registry import ToolRegistry, BaseTool, ToolResult
from .event_bus import EventBus, Event, EventType
from .planner import TradingPlan

logger = logging.getLogger(__name__)


class ExecutionResult:
    """执行结果"""
    def __init__(self):
        self.success: bool = False
        self.results: List[ToolResult] = []
        self.errors: List[str] = []
        self.feedback: Dict[str, Any] = {}


class Executor:
    """执行器：执行具体交易动作并回传环境反馈"""
    
    def __init__(
        self,
        tool_registry: ToolRegistry,
        event_bus: Optional[EventBus] = None
    ):
        self.tool_registry = tool_registry
        self.event_bus = event_bus
        self.execution_history: List[Dict[str, Any]] = []
    
    async def execute_plan(
        self,
        plan: TradingPlan,
        context: Optional[Dict[str, Any]] = None
    ) -> ExecutionResult:
        """执行交易计划"""
        result = ExecutionResult()
        
        try:
            # 发布执行开始事件
            if self.event_bus:
                await self.event_bus.publish(Event(
                    event_type=EventType.EXECUTION_STARTED,
                    data={"plan": plan.__dict__},
                    source="Executor"
                ))
            
            # 验证风险约束
            risk_check = self._check_risk_constraints(plan.risk_constraints, context)
            if not risk_check["allowed"]:
                result.errors.append(f"风险约束检查失败: {risk_check['reason']}")
                result.success = False
                return result
            
            # 按顺序执行动作
            for i, action in enumerate(plan.actions):
                tool_name = action.get("tool")
                parameters = action.get("parameters", {})
                reason = action.get("reason", "")
                
                logger.info(f"执行动作 {i+1}/{len(plan.actions)}: {tool_name} - {reason}")
                
                # 获取工具
                tool = self.tool_registry.get_tool(tool_name)
                if not tool:
                    error_msg = f"工具不存在: {tool_name}"
                    result.errors.append(error_msg)
                    logger.error(error_msg)
                    continue
                
                # 执行工具
                try:
                    tool_result = await tool.execute(**parameters)
                    result.results.append(tool_result)
                    
                    if tool_result.success:
                        logger.info(f"工具 {tool_name} 执行成功")
                        
                        # 发布工具执行成功事件
                        if self.event_bus:
                            await self.event_bus.publish(Event(
                                event_type=EventType.AGENT_STATE_CHANGED,
                                data={
                                    "tool": tool_name,
                                    "result": tool_result.data,
                                    "action_index": i
                                },
                                source="Executor"
                            ))
                    else:
                        error_msg = f"工具 {tool_name} 执行失败: {tool_result.error}"
                        result.errors.append(error_msg)
                        logger.warning(error_msg)
                
                except Exception as e:
                    error_msg = f"工具 {tool_name} 执行异常: {str(e)}"
                    result.errors.append(error_msg)
                    logger.error(error_msg, exc_info=True)
                    
                    # 发布错误事件
                    if self.event_bus:
                        await self.event_bus.publish(Event(
                            event_type=EventType.ERROR,
                            data={"error": error_msg, "tool": tool_name},
                            source="Executor"
                        ))
            
            # 构建环境反馈
            result.feedback = self._build_feedback(result, plan, context)
            result.success = len(result.errors) == 0
            
            # 记录执行历史
            self.execution_history.append({
                "plan": plan.__dict__,
                "result": {
                    "success": result.success,
                    "errors": result.errors,
                    "results_count": len(result.results)
                },
                "feedback": result.feedback
            })
            
            # 发布执行完成事件
            if self.event_bus:
                await self.event_bus.publish(Event(
                    event_type=EventType.EXECUTION_COMPLETED,
                    data={
                        "success": result.success,
                        "results_count": len(result.results),
                        "errors_count": len(result.errors),
                        "feedback": result.feedback
                    },
                    source="Executor"
                ))
            
            return result
        
        except Exception as e:
            logger.error(f"执行计划失败: {e}", exc_info=True)
            result.errors.append(f"执行异常: {str(e)}")
            result.success = False
            
            if self.event_bus:
                await self.event_bus.publish(Event(
                    event_type=EventType.ERROR,
                    data={"error": str(e), "source": "Executor"},
                    source="Executor"
                ))
            
            return result
    
    def _check_risk_constraints(
        self,
        constraints: Dict[str, Any],
        context: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """检查风险约束"""
        # 这里应该实现实际的风险检查逻辑
        # 例如：检查当前仓位、日亏损、止损等
        
        if not constraints:
            return {"allowed": True, "reason": "无约束"}
        
        # 简化版风险检查
        max_position = constraints.get("max_position_size", 1.0)
        if max_position > 1.0:
            return {"allowed": False, "reason": f"最大仓位超过100%: {max_position}"}
        
        # 可以添加更多风险检查逻辑
        # 例如：检查账户余额、当前持仓、日亏损等
        
        return {"allowed": True, "reason": "风险检查通过"}
    
    def _build_feedback(
        self,
        result: ExecutionResult,
        plan: TradingPlan,
        context: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """构建环境反馈"""
        feedback = {
            "execution_summary": {
                "total_actions": len(plan.actions),
                "successful_actions": sum(1 for r in result.results if r.success),
                "failed_actions": len(result.errors),
                "confidence": plan.confidence
            },
            "tool_results": []
        }
        
        # 汇总工具执行结果
        for tool_result in result.results:
            feedback["tool_results"].append({
                "success": tool_result.success,
                "data_summary": str(tool_result.data)[:200] if tool_result.data else None,
                "error": tool_result.error
            })
        
        # 添加市场反馈（如果有）
        market_feedback = []
        for tool_result in result.results:
            if tool_result.success and tool_result.data:
                data = tool_result.data
                if isinstance(data, dict):
                    if "price" in data:
                        market_feedback.append(f"价格: {data['price']}")
                    if "indicator" in data:
                        market_feedback.append(f"指标: {data.get('indicator')} = {data.get('value')}")
        
        if market_feedback:
            feedback["market_feedback"] = market_feedback
        
        return feedback

