from __future__ import annotations

import asyncio
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from ..config import settings
from ..market.watcher import MarketWatcher
from ..detector.anomaly import AnomalyDetector
from ..ai.interpreter import AIInterpreter
from ..alert.telegram_manager import TelegramManager

logger = logging.getLogger(__name__)


class JobScheduler:
    def __init__(self):
        self.scheduler = AsyncIOScheduler()
        self.market = MarketWatcher()
        self.detector = AnomalyDetector()
        self.ai = AIInterpreter()
        self.alert = TelegramManager()
        # 记录每个symbol的最后一次错误通知时间，避免频繁通知
        self._last_error_notification: dict[str, datetime] = {}
        
        # WebSocket 实时监控相关
        self._realtime_prices: dict[str, list[float]] = {}  # 实时价格历史（最近100条）
        self._realtime_volumes: dict[str, list[float]] = {}  # 实时成交量历史（最近100条）
        self._last_realtime_alert: dict[str, datetime] = {}  # 实时通知限流
        self._websocket_tasks: list[asyncio.Task] = []  # WebSocket 任务列表
        self._realtime_enabled = True  # 是否启用实时监控

    def start(self):
        # 定时任务：每5分钟执行一次完整扫描（用于AI分析和完整报告）
        self.scheduler.add_job(self.scan_market, "cron", minute="*/5")
        
        # WebSocket 实时监控：在调度器启动后异步启动
        if self._realtime_enabled:
            # 使用调度器的线程池来启动异步任务
            self.scheduler.add_job(
                self._start_realtime_monitoring,
                'date',  # 立即执行一次
                run_date=datetime.now() + timedelta(seconds=2)  # 延迟2秒确保调度器已启动
            )
        
        self.scheduler.start()
        logger.info("调度器已启动：定时任务 + WebSocket实时监控")

    async def scan_market(self):
        payload = {}
        for symbol in settings.symbols:
            try:
                klines = self.market.get_klines(symbol)
                closes = [float(k[4]) for k in klines]
                vols = [float(k[5]) for k in klines]
                
                # 检测异动
                price_spike = self.detector.detect_price_spike(closes)
                volume_spike = self.detector.detect_volume_spike(vols)
                
                payload[symbol] = {
                    "close": closes[-20:],
                    "volume": vols[-20:],
                    "price_spike": price_spike,
                    "volume_spike": volume_spike,
                    "current_price": closes[-1] if closes else 0,
                }
                
                # 如果成功处理，清除该symbol的错误记录
                if symbol in self._last_error_notification:
                    del self._last_error_notification[symbol]
                    
            except Exception as e:
                # 判断是否为连接错误（这里异常已经被重试过了）
                error_str = str(e).lower()
                error_type = type(e).__name__
                
                # 检查异常类型
                is_connection_error = (
                    isinstance(e, (ConnectionResetError, ConnectionAbortedError, ConnectionRefusedError)) or
                    "connection" in error_str or 
                    "reset" in error_str or 
                    "aborted" in error_str or
                    "timeout" in error_str or
                    "Connection" in error_type or
                    "10054" in error_str or  # Windows连接重置错误码
                    "远程主机强迫关闭" in str(e)
                )
                
                if is_connection_error:
                    # 只记录警告，不打印详细堆栈（因为已经重试过了）
                    logger.warning(f"处理 {symbol} 时连接失败（已重试）: {str(e)[:200]}")
                else:
                    # 非连接错误，记录详细堆栈
                    logger.warning(f"Error processing {symbol}: {e}", exc_info=True)
                
                # 如果是网络连接错误，且距离上次通知超过10分钟，才发送提醒
                # 注意：此时已经重试过3次了，所以只在需要通知时才发送
                if is_connection_error:
                    now = datetime.now()
                    last_notify = self._last_error_notification.get(symbol)
                    
                    # 如果距离上次通知超过10分钟，或者从未通知过，则发送
                    if last_notify is None or (now - last_notify) > timedelta(minutes=10):
                        try:
                            await self.alert.send_message(
                                f"⚠️ 币安API连接失败: {symbol}\n"
                                f"错误: {str(e)[:200]}\n"
                                f"已自动重试3次仍失败，系统将在下次扫描时继续尝试。\n"
                                f"请检查网络连接或代理设置。"
                            )
                            self._last_error_notification[symbol] = now
                            logger.info(f"已发送连接失败通知: {symbol}")
                        except Exception as alert_error:
                            logger.error(f"Failed to send alert: {alert_error}")
                continue

        if payload:
            try:
                text = self.ai.analyze(payload)
                if text:
                    await self.alert.send_message(text)
                else:
                    # 如果 AI 返回空，发送基本数据摘要
                    await self._send_fallback_summary(payload)
            except Exception as e:
                logger.error(f"Error sending alert: {e}", exc_info=True)
                # 即使 AI 失败，也尝试发送基本摘要
                try:
                    await self._send_fallback_summary(payload)
                except Exception as fallback_error:
                    logger.error(f"Fallback summary also failed: {fallback_error}")
    
    async def _send_fallback_summary(self, payload: Dict[str, Any]):
        """发送基本市场数据摘要（当 AI 分析失败时）"""
        summary_lines = ["📊 市场数据摘要"]
        for symbol, data in payload.items():
            price_spike = data.get("price_spike", 0)
            volume_spike = data.get("volume_spike", 0)
            current_price = data.get("current_price", 0)
            
            summary_lines.append(f"\n{symbol}:")
            summary_lines.append(f"  当前价格: ${current_price:.2f}")
            if abs(price_spike) > 2.0:
                summary_lines.append(f"  价格异动: {price_spike:.2f}σ {'📈' if price_spike > 0 else '📉'}")
            if abs(volume_spike) > 2.0:
                summary_lines.append(f"  成交量异动: {volume_spike:.2f}σ")
        
        summary_lines.append("\n💡 提示: AI 分析服务暂不可用，显示基础数据。")
        await self.alert.send_message("\n".join(summary_lines))
    
    async def _start_realtime_monitoring(self):
        """启动 WebSocket 实时监控"""
        logger.info("启动 WebSocket 实时监控...")
        
        for symbol in settings.symbols:
            # 初始化实时数据存储
            self._realtime_prices[symbol] = []
            self._realtime_volumes[symbol] = []
            
            # 为每个交易对启动 WebSocket 监听
            task = asyncio.create_task(self._monitor_symbol_realtime(symbol))
            self._websocket_tasks.append(task)
            logger.info(f"已启动 {symbol} 的实时监控")
    
    async def _monitor_symbol_realtime(self, symbol: str):
        """监控单个交易对的实时数据"""
        max_retries = 5
        retry_delay = 5  # 重连延迟（秒）
        
        while True:
            try:
                # 创建 WebSocket 监听器
                # 注意：on_message 是同步回调，需要在事件循环中调度异步处理
                def on_message(msg: Dict[str, Any]):
                    """同步回调，创建异步任务处理消息"""
                    try:
                        # 获取当前事件循环，如果不存在则创建新的
                        try:
                            loop = asyncio.get_event_loop()
                        except RuntimeError:
                            loop = asyncio.new_event_loop()
                            asyncio.set_event_loop(loop)
                        
                        # 如果循环正在运行，创建任务；否则使用 run_until_complete
                        if loop.is_running():
                            loop.create_task(self._handle_realtime_trade(symbol, msg))
                        else:
                            loop.run_until_complete(self._handle_realtime_trade(symbol, msg))
                    except Exception as callback_error:
                        logger.error(f"处理 WebSocket 消息回调错误 ({symbol}): {callback_error}")
                
                runner = self.market.stream_agg_trades(symbol, on_message=on_message)
                
                # 运行 WebSocket 连接
                await runner()
                
            except Exception as e:
                logger.error(f"WebSocket 连接错误 ({symbol}): {e}", exc_info=True)
                
                # 自动重连
                retry_success = False
                for attempt in range(max_retries):
                    try:
                        await asyncio.sleep(retry_delay * (attempt + 1))
                        logger.info(f"尝试重连 {symbol} (第 {attempt + 1}/{max_retries} 次)...")
                        retry_success = True
                        break  # 跳出重试循环，重新连接
                    except Exception as retry_error:
                        logger.error(f"重连失败 ({symbol}): {retry_error}")
                
                # 如果所有重试都失败，等待更长时间后重试
                if not retry_success:
                    logger.warning(f"{symbol} WebSocket 连接失败，60秒后重试...")
                    await asyncio.sleep(60)
    
    async def _handle_realtime_trade(self, symbol: str, trade_data: Dict[str, Any]):
        """处理实时交易数据"""
        try:
            # 解析交易数据
            price = float(trade_data.get('p', 0))  # 价格
            quantity = float(trade_data.get('q', 0))  # 成交量
            is_buyer_maker = trade_data.get('m', False)  # 是否为主动卖出
            
            if price <= 0 or quantity <= 0:
                return
            
            # 更新实时数据历史
            prices = self._realtime_prices.get(symbol, [])
            volumes = self._realtime_volumes.get(symbol, [])
            
            prices.append(price)
            volumes.append(quantity)
            
            # 只保留最近100条数据（约1-2分钟的数据，取决于交易频率）
            if len(prices) > 100:
                prices.pop(0)
            if len(volumes) > 100:
                volumes.pop(0)
            
            self._realtime_prices[symbol] = prices
            self._realtime_volumes[symbol] = volumes
            
            # 实时异动检测（需要至少10条数据）
            if len(prices) >= 10:
                await self._check_realtime_anomaly(symbol, price, quantity)
                
        except Exception as e:
            logger.error(f"处理实时交易数据错误 ({symbol}): {e}", exc_info=True)
    
    async def _check_realtime_anomaly(self, symbol: str, current_price: float, current_volume: float):
        """实时异动检测"""
        try:
            prices = self._realtime_prices.get(symbol, [])
            volumes = self._realtime_volumes.get(symbol, [])
            
            if len(prices) < 10:
                return
            
            # 计算短期价格变化率（最近10笔 vs 前10笔）
            recent_prices = prices[-10:]
            previous_prices = prices[-20:-10] if len(prices) >= 20 else prices[:-10]
            
            if not previous_prices:
                return
            
            recent_avg = sum(recent_prices) / len(recent_prices)
            previous_avg = sum(previous_prices) / len(previous_prices)
            
            if previous_avg == 0:
                return
            
            price_change_pct = ((recent_avg - previous_avg) / previous_avg) * 100
            
            # 计算成交量异动（最近10笔 vs 前10笔）
            recent_volumes = volumes[-10:]
            previous_volumes = volumes[-20:-10] if len(volumes) >= 20 else volumes[:-10]
            
            if not previous_volumes:
                return
            
            recent_vol_avg = sum(recent_volumes) / len(recent_volumes)
            previous_vol_avg = sum(previous_volumes) / len(previous_volumes)
            
            if previous_vol_avg == 0:
                return
            
            volume_change_pct = ((recent_vol_avg - previous_vol_avg) / previous_vol_avg) * 100
            
            # 异动阈值
            PRICE_THRESHOLD = 2.0  # 价格变化超过2%
            VOLUME_THRESHOLD = 3.0  # 成交量变化超过3倍（200%）
            
            # 检查是否需要发送通知（限流：同一symbol每30秒最多一次）
            now = datetime.now()
            last_alert = self._last_realtime_alert.get(symbol)
            
            should_alert = False
            alert_message = []
            
            # 价格异动检测
            if abs(price_change_pct) >= PRICE_THRESHOLD:
                should_alert = True
                direction = "📈 上涨" if price_change_pct > 0 else "📉 下跌"
                alert_message.append(f"{direction} {abs(price_change_pct):.2f}%")
            
            # 成交量异动检测
            if volume_change_pct >= VOLUME_THRESHOLD * 100:  # 转换为百分比
                should_alert = True
                alert_message.append(f"成交量放大 {volume_change_pct/100:.1f}倍")
            
            # 发送实时通知
            if should_alert and (last_alert is None or (now - last_alert) > timedelta(seconds=30)):
                message = f"🚨 实时异动: {symbol}\n"
                message += f"当前价格: ${current_price:.2f}\n"
                message += "\n".join(alert_message)
                message += f"\n\n⏱️ 检测时间: {now.strftime('%H:%M:%S')}"
                
                try:
                    await self.alert.send_message(message)
                    self._last_realtime_alert[symbol] = now
                    logger.info(f"已发送实时异动通知: {symbol} - {', '.join(alert_message)}")
                except Exception as alert_error:
                    logger.error(f"发送实时通知失败: {alert_error}")
                    
        except Exception as e:
            logger.error(f"实时异动检测错误 ({symbol}): {e}", exc_info=True)


global_scheduler: Optional[JobScheduler] = None


def ensure_scheduler_started():
    global global_scheduler
    if global_scheduler is None:
        global_scheduler = JobScheduler()
        global_scheduler.start()


