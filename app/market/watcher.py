from __future__ import annotations

import time
import logging
from typing import Any, Callable, List, Dict, Optional
from binance.client import Client
from binance.streams import BinanceSocketManager
from binance.exceptions import BinanceRequestException
import requests
from ..config import settings

logger = logging.getLogger(__name__)


class MarketWatcher:
    def __init__(self, api_key: Optional[str] = None, api_secret: Optional[str] = None):
        self._api_key = api_key or settings.binance_api_key
        self._api_secret = api_secret or settings.binance_api_secret
        self._client: Optional[Client] = None
        self._socket_manager: Optional[BinanceSocketManager] = None

    def _reset_client(self):
        """重置客户端，用于连接失败后重新连接"""
        self._client = None
        self._socket_manager = None

    @property
    def client(self) -> Client:
        """延迟初始化Binance客户端，避免启动时网络问题阻塞"""
        if self._client is None:
            self._client = Client(
                self._api_key, 
                self._api_secret,
                requests_params={'timeout': 10}  # 设置请求超时
            )
        return self._client

    @property
    def socket_manager(self) -> BinanceSocketManager:
        """延迟初始化Socket管理器"""
        if self._socket_manager is None:
            self._socket_manager = BinanceSocketManager(self.client)
        return self._socket_manager

    def _is_connection_error(self, exception: Exception) -> bool:
        """判断是否为连接错误"""
        error_str = str(exception).lower()
        error_type = type(exception).__name__
        
        # 检查异常类型本身
        if isinstance(exception, (requests.exceptions.ConnectionError, 
                                 requests.exceptions.Timeout,
                                 requests.exceptions.RequestException,
                                 ConnectionResetError,
                                 ConnectionAbortedError,
                                 ConnectionRefusedError)):
            return True
        
        # 检查异常名称
        if 'Connection' in error_type or 'ConnectionReset' in error_type:
            return True
        
        # 检查错误信息内容
        connection_indicators = [
            'connection',
            'reset',
            'aborted',
            'timeout',
            'refused',
            'unreachable',
            'network',
            '10054',  # Windows连接重置错误码
            '远程主机强迫关闭',
        ]
        
        return any(indicator in error_str for indicator in connection_indicators)

    def get_klines(self, symbol: str, interval: str = Client.KLINE_INTERVAL_5MINUTE, limit: int = 100) -> List[List[Any]]:
        """获取K线数据，带重试机制"""
        max_retries = 3
        last_exception = None
        
        for attempt in range(max_retries):
            try:
                return self.client.get_klines(symbol=symbol, interval=interval, limit=limit)
            except Exception as e:
                last_exception = e
                # 如果是连接错误，重置客户端以便下次重试
                if self._is_connection_error(e):
                    logger.debug(f"连接错误 (尝试 {attempt + 1}/{max_retries}): {symbol} - {str(e)[:100]}")
                    self._reset_client()
                    # 如果不是最后一次尝试，等待后重试
                    if attempt < max_retries - 1:
                        wait_time = min(2 ** attempt, 10)  # 指数退避，最多等待10秒
                        logger.debug(f"等待 {wait_time} 秒后重试...")
                        time.sleep(wait_time)
                        continue
                    else:
                        # 最后一次重试也失败了
                        logger.warning(f"重试 {max_retries} 次后仍失败: {symbol}")
                else:
                    # 如果不是连接错误，直接抛出异常
                    raise
        
        # 如果所有重试都失败，抛出最后的异常
        if last_exception:
            raise last_exception
        
        # 理论上不会执行到这里
        raise Exception("Unexpected error in get_klines retry logic")

    def get_ticker_price(self, symbol: str) -> float:
        """获取当前价格，带重试机制"""
        max_retries = 3
        last_exception = None
        
        for attempt in range(max_retries):
            try:
                data = self.client.get_symbol_ticker(symbol=symbol)
                return float(data["price"])  # type: ignore[index]
            except Exception as e:
                last_exception = e
                # 如果是连接错误，重置客户端以便下次重试
                if self._is_connection_error(e):
                    logger.debug(f"连接错误 (尝试 {attempt + 1}/{max_retries}): {symbol} - {str(e)[:100]}")
                    self._reset_client()
                    # 如果不是最后一次尝试，等待后重试
                    if attempt < max_retries - 1:
                        wait_time = min(2 ** attempt, 10)  # 指数退避，最多等待10秒
                        logger.debug(f"等待 {wait_time} 秒后重试...")
                        time.sleep(wait_time)
                        continue
                    else:
                        # 最后一次重试也失败了
                        logger.warning(f"重试 {max_retries} 次后仍失败: {symbol}")
                else:
                    # 如果不是连接错误，直接抛出异常
                    raise
        
        # 如果所有重试都失败，抛出最后的异常
        if last_exception:
            raise last_exception
        
        # 理论上不会执行到这里
        raise Exception("Unexpected error in get_ticker_price retry logic")

    def stream_agg_trades(self, symbol: str, on_message: Callable[[Dict[str, Any]], None]) -> Any:
        socket = self.socket_manager.aggtrade_socket(symbol=symbol.lower())

        async def _runner():
            async with socket as stream:
                while True:
                    msg = await stream.recv()
                    on_message(msg)

        return _runner


