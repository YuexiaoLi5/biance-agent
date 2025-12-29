from __future__ import annotations

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Union
from datetime import datetime, timedelta
import asyncio
import logging
import yfinance as yf
from abc import ABC, abstractmethod

from ..market.watcher import MarketWatcher

logger = logging.getLogger(__name__)


class DataProvider(ABC):
    """数据提供商抽象基类"""

    @abstractmethod
    async def get_historical_data(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        interval: str = "1d"
    ) -> pd.DataFrame:
        """获取历史数据"""
        pass

    @abstractmethod
    def get_available_symbols(self) -> List[str]:
        """获取可用交易对列表"""
        pass


class BinanceDataProvider(DataProvider):
    """币安数据提供商"""

    def __init__(self):
        self.market_watcher = MarketWatcher()

    async def get_historical_data(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        interval: str = "1d"
    ) -> pd.DataFrame:
        """获取币安历史K线数据"""
        try:
            # 将日期字符串转换为时间戳
            start_ts = int(pd.Timestamp(start_date).timestamp() * 1000)
            end_ts = int(pd.Timestamp(end_date).timestamp() * 1000)

            # 计算需要获取的K线数量（最大500条）
            interval_minutes = self._interval_to_minutes(interval)
            total_minutes = (pd.Timestamp(end_date) - pd.Timestamp(start_date)).total_seconds() / 60
            limit = min(500, int(total_minutes / interval_minutes))

            # 获取K线数据
            klines = self.market_watcher.get_klines(symbol, interval, limit)

            if not klines:
                raise ValueError(f"无法获取 {symbol} 的历史数据")

            # 转换为DataFrame
            df = pd.DataFrame(klines, columns=[
                'timestamp', 'open', 'high', 'low', 'close',
                'volume', 'close_time', 'quote_asset_volume',
                'number_of_trades', 'taker_buy_base_asset_volume',
                'taker_buy_quote_asset_volume', 'ignore'
            ])

            # 转换数据类型
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df = df.set_index('timestamp')

            numeric_columns = ['open', 'high', 'low', 'close', 'volume']
            df[numeric_columns] = df[numeric_columns].astype(float)

            # 过滤日期范围
            df = df[(df.index >= start_date) & (df.index <= end_date)]

            return df[['open', 'high', 'low', 'close', 'volume']]

        except Exception as e:
            logger.error(f"获取币安数据失败 {symbol}: {e}")
            raise

    def _interval_to_minutes(self, interval: str) -> int:
        """将间隔转换为分钟数"""
        mapping = {
            '1m': 1, '3m': 3, '5m': 5, '15m': 15, '30m': 30,
            '1h': 60, '2h': 120, '4h': 240, '6h': 360,
            '8h': 480, '12h': 720, '1d': 1440, '3d': 4320, '1w': 10080
        }
        return mapping.get(interval, 1440)

    def get_available_symbols(self) -> List[str]:
        """获取币安可用交易对"""
        # 这里应该从币安API获取，但暂时返回常用交易对
        return [
            'BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'ADAUSDT', 'SOLUSDT',
            'DOTUSDT', 'DOGEUSDT', 'AVAXUSDT', 'LTCUSDT', 'LINKUSDT'
        ]


class YahooDataProvider(DataProvider):
    """Yahoo Finance数据提供商"""

    def __init__(self):
        # Yahoo Finance支持的加密货币
        self.crypto_mapping = {
            'BTC-USD': 'BTC',
            'ETH-USD': 'ETH',
            'BNB-USD': 'BNB',
            'ADA-USD': 'ADA',
            'SOL-USD': 'SOL',
            'DOT-USD': 'DOT',
            'DOGE-USD': 'DOGE',
            'AVAX-USD': 'AVAX',
            'LTC-USD': 'LTC',
            'LINK-USD': 'LINK'
        }

    async def get_historical_data(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        interval: str = "1d"
    ) -> pd.DataFrame:
        """获取Yahoo Finance历史数据"""
        try:
            # 转换交易对格式
            yahoo_symbol = f"{symbol.replace('USDT', '')}-USD"

            # 获取数据
            data = yf.download(
                yahoo_symbol,
                start=start_date,
                end=end_date,
                interval=interval,
                progress=False
            )

            if data.empty:
                raise ValueError(f"无法获取 {symbol} 的Yahoo Finance数据")

            # 重命名列
            data = data.rename(columns={
                'Open': 'open',
                'High': 'high',
                'Low': 'low',
                'Close': 'close',
                'Volume': 'volume'
            })

            return data[['open', 'high', 'low', 'close', 'volume']]

        except Exception as e:
            logger.error(f"获取Yahoo Finance数据失败 {symbol}: {e}")
            raise

    def get_available_symbols(self) -> List[str]:
        """获取Yahoo Finance可用交易对"""
        return list(self.crypto_mapping.keys())


class CSVDataProvider(DataProvider):
    """CSV文件数据提供商"""

    def __init__(self, data_dir: str = "data"):
        self.data_dir = data_dir

    async def get_historical_data(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        interval: str = "1d"
    ) -> pd.DataFrame:
        """从CSV文件获取历史数据"""
        try:
            import os
            csv_file = os.path.join(self.data_dir, f"{symbol}_{interval}.csv")

            if not os.path.exists(csv_file):
                raise FileNotFoundError(f"数据文件不存在: {csv_file}")

            # 读取CSV文件
            df = pd.read_csv(csv_file, index_col=0, parse_dates=True)

            # 确保有必要的列
            required_columns = ['open', 'high', 'low', 'close', 'volume']
            if not all(col in df.columns for col in required_columns):
                raise ValueError(f"CSV文件缺少必要列: {required_columns}")

            # 过滤日期范围
            df = df[(df.index >= start_date) & (df.index <= end_date)]

            return df[required_columns]

        except Exception as e:
            logger.error(f"读取CSV数据失败 {symbol}: {e}")
            raise

    def get_available_symbols(self) -> List[str]:
        """获取可用的CSV数据文件"""
        import os
        import glob

        if not os.path.exists(self.data_dir):
            return []

        # 查找所有CSV文件
        csv_files = glob.glob(os.path.join(self.data_dir, "*.csv"))

        symbols = []
        for csv_file in csv_files:
            filename = os.path.basename(csv_file)
            # 假设文件名格式为 SYMBOL_INTERVAL.csv
            symbol = filename.split('_')[0]
            symbols.append(symbol)

        return list(set(symbols))


class KaggleCryptoDataset(DataProvider):
    """Kaggle加密货币数据集提供商"""

    def __init__(self, dataset_path: str = "data/kaggle_crypto"):
        self.dataset_path = dataset_path
        # Kaggle数据集通常包含多个币种的历史数据

    async def get_historical_data(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        interval: str = "1d"
    ) -> pd.DataFrame:
        """从Kaggle数据集获取数据"""
        try:
            import os
            csv_file = os.path.join(self.dataset_path, "crypto_data.csv")

            if not os.path.exists(csv_file):
                raise FileNotFoundError(f"Kaggle数据集不存在: {csv_file}")

            # 读取数据
            df = pd.read_csv(csv_file)

            # 假设数据集格式包含多个币种
            if 'symbol' in df.columns:
                df = df[df['symbol'] == symbol]
            elif 'Symbol' in df.columns:
                df = df[df['Symbol'] == symbol]

            if df.empty:
                raise ValueError(f"数据集中没有找到 {symbol} 的数据")

            # 转换时间戳
            if 'timestamp' in df.columns:
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                df = df.set_index('timestamp')
            elif 'Date' in df.columns:
                df['Date'] = pd.to_datetime(df['Date'])
                df = df.set_index('Date')

            # 确保数据类型正确
            numeric_columns = ['open', 'high', 'low', 'close', 'volume']
            for col in numeric_columns:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce')

            # 过滤日期范围
            df = df[(df.index >= start_date) & (df.index <= end_date)]

            return df[['open', 'high', 'low', 'close', 'volume']]

        except Exception as e:
            logger.error(f"读取Kaggle数据失败 {symbol}: {e}")
            raise

    def get_available_symbols(self) -> List[str]:
        """获取Kaggle数据集中可用的交易对"""
        try:
            import os
            csv_file = os.path.join(self.dataset_path, "crypto_data.csv")

            if not os.path.exists(csv_file):
                return []

            df = pd.read_csv(csv_file)
            if 'symbol' in df.columns:
                return df['symbol'].unique().tolist()
            elif 'Symbol' in df.columns:
                return df['Symbol'].unique().tolist()

        except Exception as e:
            logger.error(f"读取Kaggle数据集失败: {e}")
            return []

        return []


# 数据提供商工厂
class DataProviderFactory:
    """数据提供商工厂"""

    @staticmethod
    def create_provider(provider_type: str, **kwargs) -> DataProvider:
        """创建数据提供商"""
        providers = {
            'binance': BinanceDataProvider,
            'yahoo': YahooDataProvider,
            'csv': CSVDataProvider,
            'kaggle': KaggleCryptoDataset
        }

        if provider_type not in providers:
            raise ValueError(f"不支持的数据提供商类型: {provider_type}")

        return providers[provider_type](**kwargs)

    @staticmethod
    def get_available_providers() -> List[str]:
        """获取所有可用的数据提供商"""
        return ['binance', 'yahoo', 'csv', 'kaggle']
