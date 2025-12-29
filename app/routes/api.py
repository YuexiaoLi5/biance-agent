from fastapi import (
    APIRouter,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
    Request
)
from fastapi.encoders import jsonable_encoder
from typing import Optional, List, Callable, Awaitable
import asyncio
from pydantic import BaseModel
from ..config import settings
# 注意：使用模块引用，避免导入时的全局变量副本问题
from ..scheduler import jobs
from ..market.watcher import MarketWatcher
from ..agent.agent_factory import create_trading_agent
from ..agent.trading_agent import TradingAgent
from ..agent.event_bus import Event, EventType
from ..agent.data_observer import DataObserver
from ..alert.telegram_manager import TelegramManager
import pandas as pd
from datetime import datetime

router = APIRouter()

# 全局 Agent 实例（可选，也可以每次创建新实例）
_global_agent: Optional[TradingAgent] = None
telegram_manager = TelegramManager()
_market_watcher: Optional[MarketWatcher] = None


def get_agent() -> TradingAgent:
    """获取全局 Agent 实例"""
    global _global_agent
    if _global_agent is None:
        _global_agent = create_trading_agent(
            dry_run=True,
            auto_trading=False,
            symbols=settings.symbols
        )
    return _global_agent


def get_market_watcher() -> MarketWatcher:
    """获取全局 MarketWatcher 实例"""
    global _market_watcher
    if _market_watcher is None:
        _market_watcher = MarketWatcher()
    return _market_watcher


@router.get("/symbols")
def get_symbols():
    return {"symbols": settings.symbols}


@router.get("/market/klines")
def get_market_klines(
    symbol: str,
    interval: str = "5m",
    limit: int = 200,
):
    """获取指定交易对的 K 线数据（供前端可视化使用）"""
    watcher = get_market_watcher()
    raw_klines = watcher.get_klines(symbol, interval=interval, limit=limit)

    formatted = []
    for k in raw_klines:
        formatted.append(
            {
                "open_time": k[0],
                "open": float(k[1]),
                "high": float(k[2]),
                "low": float(k[3]),
                "close": float(k[4]),
                "volume": float(k[5]),
                "close_time": k[6],
            }
        )

    return {
        "symbol": symbol,
        "interval": interval,
        "klines": formatted,
    }


@router.get("/market/indicators")
async def get_market_indicators(symbol: str, interval: str = "5m", limit: int = 100):
    """获取指定交易对的 K 线和指标数据（供前端可视化使用）"""
    try:
        agent = get_agent()
        tool_registry = agent.tool_registry
        
        # 获取 K 线数据
        market_tool = tool_registry.get_tool("get_market_data")
        if not market_tool:
            raise HTTPException(status_code=500, detail="Market tool not available")
        
        klines_result = await market_tool.execute(
            action="klines",
            symbol=symbol,
            interval=interval,
            limit=limit
        )
        
        if not klines_result.success:
            raise HTTPException(status_code=500, detail=klines_result.error)
        
        klines = klines_result.data.get("klines", [])
        closes = [k["close"] for k in klines]
        
        # 计算指标
        indicator_tool = tool_registry.get_tool("calculate_indicator")
        indicators = {}
        
        if indicator_tool and len(closes) >= 14:
            # 计算 RSI
            rsi_values = []
            for i in range(14, len(closes)):
                rsi_data = await indicator_tool.execute(
                    indicator_type="RSI",
                    data=closes[:i+1],
                    period=14
                )
                if rsi_data.success:
                    rsi_values.append(rsi_data.data.get("value", 50))
            if rsi_values:
                indicators["rsi"] = rsi_values
            
            # 计算 MACD
            macd_values = []
            for i in range(26, len(closes)):
                macd_data = await indicator_tool.execute(
                    indicator_type="MACD",
                    data=closes[:i+1]
                )
                if macd_data.success:
                    macd_values.append(macd_data.data.get("macd", 0))
            if macd_values:
                indicators["macd"] = macd_values
            
            # 计算布林带 (BOLL)
            if len(closes) >= 20:
                boll_upper = [None] * 19  # 前 19 个点填充 None
                boll_middle = [None] * 19
                boll_lower = [None] * 19
                for i in range(19, len(closes)):
                    # 计算 SMA(20)，使用 i-19 到 i（包含 i）
                    sma20 = sum(closes[i-19:i+1]) / 20
                    # 计算标准差
                    variance = sum((c - sma20) ** 2 for c in closes[i-19:i+1]) / 20
                    std = variance ** 0.5
                    boll_upper.append(sma20 + 2 * std)
                    boll_middle.append(sma20)
                    boll_lower.append(sma20 - 2 * std)
                if boll_upper:
                    indicators["boll"] = {
                        "upper": boll_upper,
                        "middle": boll_middle,
                        "lower": boll_lower
                    }
            
            # 计算 KDJ
            if len(klines) >= 9:
                highs = [k["high"] for k in klines]
                lows = [k["low"] for k in klines]
                k_values = []
                d_values = []
                j_values = []
                
                for i in range(8, len(closes)):
                    # 计算 RSV
                    period_high = max(highs[i-8:i+1])
                    period_low = min(lows[i-8:i+1])
                    if period_high != period_low:
                        rsv = (closes[i] - period_low) / (period_high - period_low) * 100
                    else:
                        rsv = 50
                    
                    # 计算 K, D, J
                    if i == 8:
                        k = 50
                        d = 50
                    else:
                        k = (2 * k_values[-1] + rsv) / 3
                        d = (2 * d_values[-1] + k) / 3
                    j = 3 * k - 2 * d
                    
                    k_values.append(k)
                    d_values.append(d)
                    j_values.append(j)
                
                if k_values:
                    indicators["kdj"] = {
                        "k": k_values,
                        "d": d_values,
                        "j": j_values
                    }
        
        return {
            "symbol": symbol,
            "klines": klines,
            "indicators": indicators
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/trigger/scan")
async def trigger_scan():
    """手动触发市场扫描"""
    # 如果调度器未初始化，尝试启动
    if jobs.global_scheduler is None:
        jobs.ensure_scheduler_started()
    if jobs.global_scheduler:
        await jobs.global_scheduler.scan_market()
        return {"status": "completed", "message": "Market scan completed"}
    return {"status": "error", "message": "Scheduler not initialized"}


@router.get("/status")
def get_status():
    """获取系统状态"""
    agent = get_agent()
    return {
        "scheduler_running": jobs.global_scheduler is not None,
        "symbols": settings.symbols,
        "telegram_configured": bool(settings.telegram_bot_token and settings.telegram_chat_id),
        "binance_configured": bool(settings.binance_api_key),
        "llm_configured": bool(settings.openai_api_key or settings.dashscope_api_key),
        "agent_state": agent.state.value if agent else None,
        "agent_auto_trading": agent.auto_trading if agent else False,
        "current_strategy": agent.current_strategy.name if agent and agent.current_strategy else None
    }


# ========== Agent 相关 API ==========

class RunCycleRequest(BaseModel):
    symbol: Optional[str] = None


@router.get("/agent/history")
async def get_agent_history(limit: int = 20):
    """获取 Agent 最近的循环历史，用于前端时间线展示"""
    try:
        agent = get_agent()

        history = []
        obs_hist = agent.observation_history[-limit:]
        plan_hist = agent.plan_history[-limit:]
        exec_hist = agent.execution_history[-limit:]

        length = min(len(obs_hist), len(plan_hist), len(exec_hist))

        for i in range(-length, 0):
            obs = agent.observation_history[i]
            plan = agent.plan_history[i]
            exec_result = agent.execution_history[i]

            history.append(
                {
                    "symbol": obs.get("symbol"),
                    "timestamp": obs.get("timestamp"),
                    "price": obs.get("price"),
                    "price_change": obs.get("price_change"),
                    "confidence": plan.confidence,
                    "actions_count": len(plan.actions),
                    "success": exec_result.success,
                    "errors_count": len(exec_result.errors),
                }
            )

        return {"history": history}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/agent/execution-history")
async def get_execution_history(limit: int = 10):
    """获取执行历史，用于前端时间线展示（简化版）"""
    try:
        from datetime import datetime
        agent = get_agent()
        history = []
        
        # 从执行历史中提取信息
        for i, exec_result in enumerate(agent.execution_history[-limit:]):
            # 尝试找到对应的 plan 和 observation
            plan_idx = len(agent.plan_history) - len(agent.execution_history) + i
            obs_idx = len(agent.observation_history) - len(agent.execution_history) + i
            
            symbol = "BTCUSDT"
            confidence = 0.5
            timestamp = datetime.now().isoformat()
            
            if 0 <= obs_idx < len(agent.observation_history):
                obs = agent.observation_history[obs_idx]
                symbol = obs.get("symbol", "BTCUSDT")
                if obs.get("timestamp"):
                    timestamp = datetime.fromtimestamp(obs.get("timestamp")).isoformat()
            
            if 0 <= plan_idx < len(agent.plan_history):
                plan = agent.plan_history[plan_idx]
                confidence = plan.confidence
            
            history.append({
                "symbol": symbol,
                "timestamp": timestamp,
                "success": exec_result.success,
                "confidence": confidence,
                "error": exec_result.errors[0] if exec_result.errors else None
            })
        
        return {"history": history}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

        # 按时间排序（旧到新）
        history = sorted(history, key=lambda x: x.get("timestamp") or 0)
        return {"history": history}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/agent/cycle")
async def run_agent_cycle(request: RunCycleRequest):
    """运行 Agent 的感知-规划-执行循环"""
    try:
        agent = get_agent()
        result = await agent.run_cycle(symbol=request.symbol)
        return {
            "success": result.get("success", False),
            "observation": result.get("observation"),
            "plan": result.get("plan"),
            "execution_result": result.get("execution_result"),
            "error": result.get("error")
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/agent/strategy/{strategy_name}/activate")
async def activate_strategy(strategy_name: str):
    """激活策略"""
    try:
        agent = get_agent()
        success = agent.activate_strategy(strategy_name)
        if success:
            return {"status": "success", "message": f"策略 {strategy_name} 已激活"}
        else:
            raise HTTPException(status_code=404, detail=f"策略 {strategy_name} 不存在")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/agent/strategy/deactivate")
async def deactivate_strategy():
    """停用当前策略"""
    try:
        agent = get_agent()
        agent.deactivate_strategy()
        return {"status": "success", "message": "策略已停用"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/agent/strategies")
async def list_strategies():
    """列出所有可用策略"""
    try:
        agent = get_agent()
        strategies = agent.strategy_registry.list_strategies()
        return {
            "strategies": [
                {
                    "name": s.name,
                    "description": s.description,
                    "active": s == agent.current_strategy
                }
                for s in strategies
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/agent/auto-trading")
async def set_auto_trading(enabled: bool):
    """设置自动交易模式"""
    try:
        agent = get_agent()
        agent.set_auto_trading(enabled)
        return {"status": "success", "auto_trading": enabled}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/agent/state")
async def get_agent_state():
    """获取 Agent 状态"""
    try:
        agent = get_agent()
        return {
            "state": agent.state.value,
            "current_strategy": agent.current_strategy.name if agent.current_strategy else None,
            "auto_trading": agent.auto_trading,
            "symbols": agent.symbols,
            "observation_count": len(agent.observation_history),
            "plan_count": len(agent.plan_history),
            "execution_count": len(agent.execution_history)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ========== WebSocket: Event Stream ==========

def _event_to_payload(event: Event) -> dict:
    return jsonable_encoder({
        "type": event.event_type.value,
        "timestamp": event.timestamp.isoformat() if event.timestamp else None,
        "source": event.source,
        "data": event.data
    })


@router.websocket("/ws/events")
async def websocket_events(websocket: WebSocket):
    await websocket.accept()
    agent = get_agent()
    event_bus = agent.event_bus
    queue: asyncio.Queue[Event] = asyncio.Queue()

    async def handler(event: Event):
        await queue.put(event)

    subscribed_types = list(EventType)
    for event_type in subscribed_types:
        event_bus.subscribe(event_type, handler, async_handler=True)

    try:
        # 先发送历史事件
        history = event_bus.get_history(limit=20)
        for item in history:
            await websocket.send_json(_event_to_payload(item))

        # 持续推送新事件
        while True:
            event = await queue.get()
            await websocket.send_json(_event_to_payload(event))
    except WebSocketDisconnect:
        pass
    except Exception as e:
        await websocket.close(code=1011, reason=str(e))
    finally:
        for event_type in subscribed_types:
            event_bus.unsubscribe(event_type, handler)


# ========== Telegram Webhook ==========

HELP_TEXT = (
    "🤖 可用命令：\n"
    "/status - 查看 Agent 状态\n"
    "/strategies - 查看策略列表\n"
    "/activate <策略名> - 激活策略\n"
    "/deactivate - 停用当前策略\n"
    "/cycle [交易对] - 运行一次感知-规划-执行循环（默认 BTCUSDT）\n"
    "/help - 查看帮助"
)


@router.post("/telegram/webhook/{secret}")
async def telegram_webhook(secret: str, request: Request):
    """Telegram Webhook：处理命令并调用 Agent API"""
    if not settings.telegram_webhook_secret or secret != settings.telegram_webhook_secret:
        raise HTTPException(status_code=403, detail="Invalid webhook secret")
    if not settings.telegram_bot_token:
        raise HTTPException(status_code=400, detail="Telegram bot not configured")

    payload = await request.json()
    message = payload.get("message") or payload.get("edited_message") or payload.get("channel_post")
    if not message:
        return {"ok": True}

    chat = message.get("chat") or {}
    chat_id = str(chat.get("id"))
    text = (message.get("text") or "").strip()

    if not chat_id or not text:
        return {"ok": True}

    try:
        response = await _handle_telegram_command(text)
        if response:
            await telegram_manager.send_message(response, chat_id=chat_id)
    except Exception as e:
        await telegram_manager.send_message(f"⚠️ 命令处理失败：{str(e)}", chat_id=chat_id)

    return {"ok": True}


async def _handle_telegram_command(text: str) -> str:
    command_parts = text.strip().split()
    if not command_parts:
        return HELP_TEXT

    command = command_parts[0].lower()
    args = command_parts[1:]
    agent = get_agent()

    if command in ("/start", "/help"):
        return HELP_TEXT

    if command == "/status":
        return (
            f"🤖 Agent 状态：{agent.state.value}\n"
            f"当前策略：{agent.current_strategy.name if agent.current_strategy else '无'}\n"
            f"自动交易：{'开启' if agent.auto_trading else '关闭'}\n"
            f"观察次数：{len(agent.observation_history)}\n"
            f"规划次数：{len(agent.plan_history)}\n"
            f"执行次数：{len(agent.execution_history)}"
        )

    if command == "/strategies":
        strategies = agent.strategy_registry.list_strategies()
        if not strategies:
            return "未注册任何策略。"
        lines = ["📋 策略列表："]
        for s in strategies:
            prefix = "✅" if agent.current_strategy and agent.current_strategy.name == s.name else "▫️"
            lines.append(f"{prefix} {s.name} - {s.description}")
        return "\n".join(lines)

    if command == "/activate":
        if not args:
            return "请提供策略名称，例如：/activate SMA_Strategy"
        strategy_name = args[0]
        success = agent.activate_strategy(strategy_name)
        if success:
            return f"✅ 策略 {strategy_name} 已激活。"
        return f"❌ 策略 {strategy_name} 不存在。"

    if command == "/deactivate":
        if agent.current_strategy is None:
            return "当前没有激活的策略。"
        name = agent.current_strategy.name
        agent.deactivate_strategy()
        return f"⚠️ 策略 {name} 已停用。"

    if command == "/cycle":
        symbol = args[0] if args else (agent.symbols[0] if agent.symbols else "BTCUSDT")
        result = await agent.run_cycle(symbol=symbol)
        if result.get("success"):
            plan = result.get("plan") or {}
            execution = result.get("execution_result") or {}
            confidence = plan.get("confidence", "N/A")
            actions = len(plan.get("actions", []))
            errors = execution.get("errors") or []
            summary = (
                f"✅ 循环执行成功 ({symbol})\n"
                f"- 计划信心度: {confidence}\n"
                f"- 动作数量: {actions}\n"
                f"- 执行结果: {'成功' if execution.get('success') else '存在错误'}"
            )
            if errors:
                summary += "\n- 错误: " + "; ".join(errors[:3])
            return summary
        return f"⚠️ 循环执行失败: {result.get('error', '未知错误')}"

    return f"未知命令：{text}\n\n{HELP_TEXT}"


# 市场分析相关API
_data_observer = None

def get_data_observer():
    """获取数据观察器实例"""
    global _data_observer
    if _data_observer is None:
        _data_observer = DataObserver()
    return _data_observer


@router.get("/market-analysis/{symbol}")
async def get_market_analysis(symbol: str, periods: int = 50):
    """
    获取市场技术分析数据

    Args:
        symbol: 交易对符号，如 BTCUSDT
        periods: 分析的历史周期数，默认50

    Returns:
        完整的市场分析数据
    """
    try:
        # 获取市场数据
        market_watcher = get_market_watcher()

        # 获取历史K线数据
        klines = market_watcher.get_klines(symbol, "1d", limit=max(periods + 10, 100))

        if not klines:
            raise HTTPException(status_code=404, detail=f"未找到 {symbol} 的市场数据")

        # 转换为DataFrame
        df = pd.DataFrame(klines, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')

        # 获取数据观察器
        observer = get_data_observer()

        # 获取当前持仓信息（如果有的话）
        agent = get_agent()
        position_info = None

        # 这里可以扩展为获取真实的持仓信息
        # position_info = agent.get_position_info(symbol)

        # 进行市场观察
        current_timestamp = datetime.now()
        analysis = observer.observe_market(
            market_data=df,
            current_timestamp=current_timestamp,
            symbol=symbol,
            position_info=position_info
        )

        return {
            "symbol": symbol,
            "analysis": analysis,
            "data_points": len(df),
            "indicators_calculated": len(analysis.get('technical_indicators', {})),
            "timestamp": current_timestamp.isoformat()
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"市场分析失败: {str(e)}")


@router.get("/market-analysis/{symbol}/indicators")
async def get_technical_indicators(symbol: str, periods: int = 50):
    """
    获取技术指标数据

    Args:
        symbol: 交易对符号
        periods: 计算周期

    Returns:
        技术指标数据
    """
    try:
        # 获取市场数据
        market_watcher = get_market_watcher()
        klines = market_watcher.get_klines(symbol, "1d", limit=max(periods + 10, 100))

        if not klines:
            raise HTTPException(status_code=404, detail=f"未找到 {symbol} 的市场数据")

        # 转换为DataFrame
        df = pd.DataFrame(klines, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')

        # 获取数据观察器并计算指标
        observer = get_data_observer()
        indicators = observer._calculate_technical_indicators(df)

        return {
            "symbol": symbol,
            "indicators": indicators,
            "available_indicators": list(indicators.keys()),
            "data_points_used": len(df)
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取技术指标失败: {str(e)}")


@router.get("/market-analysis/{symbol}/chart-data")
async def get_chart_data(symbol: str, periods: int = 100):
    """
    获取图表数据

    Args:
        symbol: 交易对符号
        periods: 数据周期数

    Returns:
        图表所需的数据
    """
    try:
        # 获取市场数据
        market_watcher = get_market_watcher()
        klines = market_watcher.get_klines(symbol, "1d", limit=periods)

        if not klines:
            raise HTTPException(status_code=404, detail=f"未找到 {symbol} 的市场数据")

        # 转换为适合前端图表的数据格式
        chart_data = []
        for kline in klines[-periods:]:  # 只返回请求的周期数
            chart_data.append({
                "timestamp": kline[0],  # 时间戳
                "open": float(kline[1]),
                "high": float(kline[2]),
                "low": float(kline[3]),
                "close": float(kline[4]),
                "volume": float(kline[5])
            })

        return {
            "symbol": symbol,
            "data": chart_data,
            "count": len(chart_data)
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取图表数据失败: {str(e)}")


