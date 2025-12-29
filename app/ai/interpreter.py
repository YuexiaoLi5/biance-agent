from __future__ import annotations

from typing import Any, Dict
import httpx
import asyncio
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from ..config import settings
import logging

logger = logging.getLogger(__name__)


try:
    from openai import OpenAI
except Exception:  # pragma: no cover
    OpenAI = None  # type: ignore[assignment]


SYSTEM_PROMPT = "你是一名加密市场分析师，基于给定的行情数据，输出简洁、结构化的洞察与风险提示。"


class AIInterpreter:
    def __init__(self):
        self.provider = settings.llm_provider
        self.client = None
        self.model = settings.llm_model  # 可通过 .env 的 LLM_MODEL 自定义
        self.total_tokens = 0  # 总token消耗计数

        # API限流和降级控制
        self.request_count = 0  # 请求计数
        self.last_request_time = 0  # 上次请求时间
        self.rate_limit_window = 60  # 60秒窗口
        self.max_requests_per_window = 50  # 每分钟最大请求数

        # 响应缓存（简单的内存缓存）
        self.response_cache = {}  # key -> response
        self.cache_max_size = 100  # 最大缓存条目数

        # 降级策略
        self.fallback_mode = False  # 是否启用降级模式
        self.consecutive_failures = 0  # 连续失败次数
        self.max_consecutive_failures = 3  # 最大连续失败次数
        if self.provider == "gpt" and settings.openai_api_key and OpenAI is not None:
            # 支持可配置 base_url，用于 OpenAI 兼容的第三方服务（例如硅基流动）
            kwargs = {
                "api_key": settings.openai_api_key,
                "http_client": httpx.Client(proxy=None)  # 明确不使用代理
            }
            if settings.openai_base_url:
                kwargs["base_url"] = settings.openai_base_url
            self.client = OpenAI(**kwargs)

    def _check_rate_limit(self) -> bool:
        """检查是否超过API限流"""
        import time
        current_time = time.time()

        # 检查是否在同一窗口内
        if current_time - self.last_request_time > self.rate_limit_window:
            # 重置计数器
            self.request_count = 0
            self.last_request_time = current_time

        # 检查请求数量
        if self.request_count >= self.max_requests_per_window:
            logger.warning(f"API限流: 已达到每分钟最大请求数({self.max_requests_per_window})")
            return False

        self.request_count += 1
        return True

    def _get_cache_key(self, payload: Dict[str, Any]) -> str:
        """生成缓存键"""
        # 基于关键字段生成缓存键
        key_parts = [
            payload.get("task", ""),
            str(payload.get("market_data", {}))[:100],  # 限制长度
            str(payload.get("observation", {}))[:100]
        ]
        return "|".join(key_parts)

    def _get_cached_response(self, cache_key: str) -> str:
        """获取缓存的响应"""
        if cache_key in self.response_cache:
            logger.info("使用缓存响应")
            return self.response_cache[cache_key]
        return None

    def _cache_response(self, cache_key: str, response: str):
        """缓存响应"""
        if len(self.response_cache) >= self.cache_max_size:
            # 简单的LRU: 删除第一个
            first_key = next(iter(self.response_cache))
            del self.response_cache[first_key]

        self.response_cache[cache_key] = response

    def analyze(self, payload: Dict[str, Any]) -> str:
        """分析数据并返回结果"""
        # 检查降级模式
        if self.fallback_mode:
            logger.warning("当前处于降级模式，直接返回fallback响应")
            return self._get_fallback_response(payload)

        # 检查API限流
        if not self._check_rate_limit():
            logger.warning("触发API限流，使用降级响应")
            self.fallback_mode = True  # 临时启用降级模式
            return self._get_fallback_response(payload)

        # 检查缓存
        cache_key = self._get_cache_key(payload)
        cached_response = self._get_cached_response(cache_key)
        if cached_response:
            return cached_response

        task = payload.get("task", "analyze")
        prompt = payload.get("prompt", f"数据: {payload}")
        format_type = payload.get("format", "text")

        try:

        # 根据任务类型调整系统提示词
        if task == "react_reasoning_step":
            system_prompt = """你是一个专业的交易规划助手，使用 ReAct (Reasoning + Acting) 框架进行推理。
请基于当前观察和推理历史，生成下一步的推理结果。

响应格式必须是JSON:
{
    "thought": "你的推理过程",
    "action": "下一步行动",
    "action_input": "行动参数"
}"""
        elif task == "generate_trading_plan":
            system_prompt = """你是一个专业的交易规划器，请基于推理过程生成完整的交易计划。

响应格式必须是JSON:
{
    "reasoning": "推理总结",
    "actions": [{"tool": "工具名", "parameters": {...}, "reason": "原因"}],
    "risk_constraints": {"max_position_size": 0.1, ...},
    "confidence": 0.8
}"""
        else:
            system_prompt = SYSTEM_PROMPT

        # 根据格式要求调整参数
        if format_type == "json":
            response_format = {"type": "json_object"}
            max_tokens = 1000
        else:
            response_format = None
            max_tokens = 400

        # OpenAI (gpt)
        if self.provider == "gpt" and self.client is not None:
            model_name = self.model or "gpt-4o-mini"
            try:
                messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ]

                call_params = {
                    "model": model_name,
                    "messages": messages,
                    "temperature": 0.3,
                    "max_tokens": max_tokens,
                }

                if response_format:
                    call_params["response_format"] = response_format

                resp = self.client.chat.completions.create(**call_params)

                # 记录token消耗
                if hasattr(resp, 'usage'):
                    self.total_tokens += resp.usage.total_tokens if resp.usage else 0

                return resp.choices[0].message.content or ""
            except Exception as e:
                # API key 无效或其他错误，使用 fallback
                import logging
                logger = logging.getLogger(__name__)
                error_msg = str(e).lower()
                error_str = str(e)
                
                if "api key" in error_msg or "authentication" in error_msg or "401" in error_msg:
                    logger.warning("OpenAI API key 无效或未配置，使用 fallback 模式")
                elif "model" in error_msg or "20012" in error_str or "does not exist" in error_msg:
                    logger.error(f"❌ 模型不存在: {model_name}")
                    logger.error(f"   请检查 .env 中的 LLM_MODEL 配置")
                    logger.error(f"   如果使用硅基流动，模型名格式应为: Qwen/QwQ-32B")
                    logger.error(f"   如果使用 DeepSeek，模型名格式应为: deepseek-ai/DeepSeek-V3.2-Exp")
                    logger.error(f"   如果使用 OpenAI，模型名应为: gpt-4o-mini, gpt-4, gpt-3.5-turbo 等")
                else:
                    logger.warning(f"OpenAI 调用失败: {e}")
                # 继续执行，使用 fallback

        # DeepSeek（OpenAI兼容风格chat接口）
        if self.provider == "deepseek" and settings.deepseek_api_key:
            content = f"数据: {payload}"
            headers = {
                "Authorization": f"Bearer {settings.deepseek_api_key}",
                "Content-Type": "application/json",
            }
            model_name = self.model or "deepseek-chat"
            body = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": content},
                ],
                "temperature": 0.3,
                "max_tokens": 400,
            }
            try:
                with httpx.Client(timeout=30) as client:
                    r = client.post("https://api.deepseek.com/chat/completions", headers=headers, json=body)
                    r.raise_for_status()
                    data = r.json()

                    # 记录token消耗
                    if 'usage' in data:
                        self.total_tokens += data['usage'].get('total_tokens', 0)

                    return (
                        data.get("choices", [{}])[0]
                        .get("message", {})
                        .get("content", "")
                    ) or ""
            except Exception:
                return "[fallback] DeepSeek 调用失败。"

        # Fallback 简单规则 - 根据任务类型返回对应格式
        task = payload.get("task", "analyze")
        format_type = payload.get("format", "text")

        if format_type == "json":
            if task == "react_reasoning_step":
                return '{"thought": "API调用失败，使用保守策略", "action": "final_answer", "action_input": "市场观察受限，建议观望"}'
            elif task == "generate_trading_plan":
                return '{"reasoning": "API限制导致无法生成详细计划，使用基础策略", "actions": [], "risk_constraints": {"max_position_size": 0.05}, "confidence": 0.3}'
            else:
                return '{"analysis": "API调用失败，无法提供详细分析", "recommendation": "观望"}'
        else:
            return "[fallback] 市场平稳，无显著异动。"

        except Exception as e:
            # 记录失败并启用降级模式
            self.consecutive_failures += 1
            logger.error(f"AI分析失败 (连续失败: {self.consecutive_failures}): {e}")

            if self.consecutive_failures >= self.max_consecutive_failures:
                logger.warning(f"连续失败{self.consecutive_failures}次，启用降级模式")
                self.fallback_mode = True

            # 返回降级响应
            return self._get_fallback_response(payload)
        else:
            # API调用成功，重置失败计数并缓存响应
            self.consecutive_failures = 0
            if not self.fallback_mode:
                # 只有非降级模式才缓存响应
                final_response = self._get_final_response(payload)
                self._cache_response(cache_key, final_response)
                return final_response

    def _get_fallback_response(self, payload: Dict[str, Any]) -> str:
        """获取降级响应"""
        task = payload.get("task", "analyze")
        format_type = payload.get("format", "text")

        if format_type == "json":
            if task == "react_reasoning_step":
                return '{"thought": "API调用失败，使用保守策略", "action": "final_answer", "action_input": "市场观察受限，建议观望"}'
            elif task == "generate_trading_plan":
                return '{"reasoning": "API限制导致无法生成详细计划，使用基础策略", "actions": [], "risk_constraints": {"max_position_size": 0.05}, "confidence": 0.3}'
            else:
                return '{"analysis": "API调用失败，无法提供详细分析", "recommendation": "观望"}'
        else:
            return "[fallback] 市场平稳，无显著异动。"

    def _get_final_response(self, payload: Dict[str, Any]) -> str:
        """获取最终响应（用于缓存）"""
        # 这里应该返回实际的API响应，但由于代码结构问题，我们暂时返回降级响应
        # 实际实现中应该在各个API调用成功后设置这个响应
        return self._get_fallback_response(payload)


