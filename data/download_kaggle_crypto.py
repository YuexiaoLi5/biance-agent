#!/usr/bin/env python3
"""
Kaggle 加密货币数据集下载器

下载和处理常用的加密货币量化数据集，用于策略验证。
"""

import os
import pandas as pd
import requests
import zipfile
from pathlib import Path
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class KaggleCryptoDownloader:
    """Kaggle加密货币数据集下载器"""

    def __init__(self, data_dir="data/kaggle_crypto"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def download_dataset(self, dataset_name: str, file_name: str = None) -> str:
        """
        下载Kaggle数据集

        Args:
            dataset_name: 数据集名称，如 "allen-investing/cryptocurrency-price-history"
            file_name: 指定的文件名，如果为None则自动选择第一个CSV文件

        Returns:
            下载的文件路径
        """
        try:
            # 这里需要Kaggle API密钥
            # 用户需要在 https://www.kaggle.com/account 创建API token
            # 并将其放在 ~/.kaggle/kaggle.json

            import kaggle

            logger.info(f"下载数据集: {dataset_name}")

            # 下载数据集
            kaggle.api.dataset_download_files(
                dataset_name,
                path=str(self.data_dir),
                unzip=True
            )

            # 查找CSV文件
            csv_files = list(self.data_dir.glob("*.csv"))

            if not csv_files:
                raise FileNotFoundError("下载的数据集中没有找到CSV文件")

            # 选择指定的文件或第一个文件
            if file_name:
                target_file = self.data_dir / file_name
                if target_file.exists():
                    return str(target_file)
                else:
                    logger.warning(f"指定的文件 {file_name} 不存在，使用第一个CSV文件")

            return str(csv_files[0])

        except ImportError:
            logger.error("需要安装Kaggle包: pip install kaggle")
            logger.info("或者手动下载数据集并放置在 data/kaggle_crypto/ 目录中")
            return self._manual_download_instructions(dataset_name)

        except Exception as e:
            logger.error(f"下载数据集失败: {e}")
            return self._manual_download_instructions(dataset_name)

    def _manual_download_instructions(self, dataset_name: str) -> str:
        """提供手动下载说明"""
        instructions = f"""
# 手动下载 {dataset_name} 数据集:
# 1. 访问: https://www.kaggle.com/{dataset_name}
# 2. 点击 "Download" 下载ZIP文件
# 3. 解压到: {self.data_dir}/
# 4. 确保目录中包含 crypto_data.csv 或类似CSV文件

# 常用数据集:
# - allen-investing/cryptocurrency-price-history
# - varpit94/cryptocurrency-market-data
# - rush4ratio/crypto-data-analysis
        """
        logger.info(instructions)
        return "manual_download_required"

    def preprocess_crypto_data(self, csv_file: str) -> pd.DataFrame:
        """
        预处理加密货币数据

        Args:
            csv_file: CSV文件路径

        Returns:
            处理后的DataFrame
        """
        try:
            logger.info(f"预处理数据文件: {csv_file}")
            df = pd.read_csv(csv_file)

            # 检查数据格式并标准化
            df = self._standardize_columns(df)
            df = self._clean_data(df)
            df = self._add_technical_indicators(df)

            # 保存处理后的数据
            processed_file = str(Path(csv_file).parent / "processed_crypto_data.csv")
            df.to_csv(processed_file, index=False)

            logger.info(f"数据预处理完成，保存至: {processed_file}")
            logger.info(f"数据概览: {len(df)} 行, {len(df.columns)} 列")
            logger.info(f"时间范围: {df['timestamp'].min()} 至 {df['timestamp'].max()}")

            return df

        except Exception as e:
            logger.error(f"数据预处理失败: {e}")
            raise

    def _standardize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """标准化列名"""
        # 常见的列名映射
        column_mappings = {
            # 时间列
            'Date': 'timestamp', 'date': 'timestamp', 'Time': 'timestamp',
            'timestamp': 'timestamp', 'datetime': 'timestamp',

            # 价格列
            'Open': 'open', 'open': 'open', 'Open_price': 'open',
            'High': 'high', 'high': 'high', 'High_price': 'high',
            'Low': 'low', 'low': 'low', 'Low_price': 'low',
            'Close': 'close', 'close': 'close', 'Close_price': 'close',
            'Adj Close': 'close', 'Adj_close': 'close',

            # 交易量
            'Volume': 'volume', 'volume': 'volume', 'Volume_USD': 'volume',

            # 交易对标识
            'Symbol': 'symbol', 'symbol': 'symbol', 'Asset': 'symbol',
            'Coin': 'symbol', 'Cryptocurrency': 'symbol'
        }

        # 重命名列
        df = df.rename(columns=column_mappings)

        # 确保必要的列存在
        required_columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        missing_columns = [col for col in required_columns if col not in df.columns]

        if missing_columns:
            raise ValueError(f"数据缺少必要的列: {missing_columns}")

        return df

    def _clean_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """清理数据"""
        # 转换时间戳
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')

        # 删除无效数据
        df = df.dropna(subset=['timestamp', 'open', 'high', 'low', 'close'])

        # 确保价格为正数
        price_columns = ['open', 'high', 'low', 'close']
        for col in price_columns:
            df = df[df[col] > 0]

        # 排序
        df = df.sort_values('timestamp').reset_index(drop=True)

        # 删除重复数据
        df = df.drop_duplicates(subset=['timestamp', 'symbol'] if 'symbol' in df.columns else ['timestamp'])

        return df

    def _add_technical_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """添加技术指标"""
        try:
            # 计算简单的移动平均线
            df['MA5'] = df['close'].rolling(window=5).mean()
            df['MA20'] = df['close'].rolling(window=20).mean()
            df['MA50'] = df['close'].rolling(window=50).mean()

            # 计算RSI
            def calculate_rsi(data, period=14):
                delta = data.diff()
                gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
                loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
                rs = gain / loss
                return 100 - (100 / (1 + rs))

            df['RSI'] = calculate_rsi(df['close'])

            # 计算波动率
            df['returns'] = df['close'].pct_change()
            df['volatility'] = df['returns'].rolling(window=20).std() * (252 ** 0.5)  # 年化波动率

            logger.info("已添加技术指标: MA5, MA20, MA50, RSI, 波动率")

        except Exception as e:
            logger.warning(f"添加技术指标失败: {e}")

        return df


class CryptoDatasetManager:
    """加密货币数据集管理器"""

    RECOMMENDED_DATASETS = {
        'price_history': {
            'name': 'allen-investing/cryptocurrency-price-history',
            'description': '完整的加密货币价格历史数据',
            'symbols': ['BTC', 'ETH', 'LTC', 'XRP', 'ADA'],
            'timeframe': '日线'
        },
        'market_data': {
            'name': 'varpit94/cryptocurrency-market-data',
            'description': '加密货币市场数据，包含多个指标',
            'symbols': ['BTC', 'ETH', 'BNB', 'ADA', 'SOL'],
            'timeframe': '日线'
        },
        'analysis_data': {
            'name': 'rush4ratio/crypto-data-analysis',
            'description': '用于数据分析的加密货币数据集',
            'symbols': ['BTC', 'ETH', 'LTC', 'XRP'],
            'timeframe': '日线'
        }
    }

    def __init__(self):
        self.downloader = KaggleCryptoDownloader()

    def setup_dataset(self, dataset_key: str = 'price_history') -> str:
        """
        设置和下载指定的数据集

        Args:
            dataset_key: 数据集键名

        Returns:
            处理后的数据文件路径
        """
        if dataset_key not in self.RECOMMENDED_DATASETS:
            available = list(self.RECOMMENDED_DATASETS.keys())
            raise ValueError(f"未知的数据集: {dataset_key}. 可用选项: {available}")

        dataset_info = self.RECOMMENDED_DATASETS[dataset_key]
        dataset_name = dataset_info['name']

        logger.info(f"设置数据集: {dataset_name}")
        logger.info(f"描述: {dataset_info['description']}")
        logger.info(f"支持的交易对: {', '.join(dataset_info['symbols'])}")
        logger.info(f"时间框架: {dataset_info['timeframe']}")

        # 下载数据集
        csv_file = self.downloader.download_dataset(dataset_name)

        if csv_file == "manual_download_required":
            logger.info("请手动下载数据集后重新运行")
            return None

        # 预处理数据
        processed_df = self.downloader.preprocess_crypto_data(csv_file)

        logger.info(f"数据集 {dataset_key} 设置完成!")
        logger.info(f"数据行数: {len(processed_df)}")
        logger.info(f"时间范围: {processed_df['timestamp'].min()} 至 {processed_df['timestamp'].max()}")

        if 'symbol' in processed_df.columns:
            symbols = processed_df['symbol'].unique()
            logger.info(f"包含的交易对: {list(symbols)}")

        return str(self.downloader.data_dir / "processed_crypto_data.csv")

    def list_available_datasets(self):
        """列出可用的数据集"""
        print("🔍 可用的 Kaggle 加密货币数据集:")
        print("=" * 60)

        for key, info in self.RECOMMENDED_DATASETS.items():
            print(f"📊 {key}")
            print(f"   数据集: {info['name']}")
            print(f"   描述: {info['description']}")
            print(f"   交易对: {', '.join(info['symbols'])}")
            print(f"   时间: {info['timeframe']}")
            print()


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description="下载和处理Kaggle加密货币数据集")
    parser.add_argument(
        "--dataset",
        choices=list(CryptoDatasetManager.RECOMMENDED_DATASETS.keys()),
        default="price_history",
        help="要下载的数据集"
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="列出所有可用数据集"
    )

    args = parser.parse_args()

    manager = CryptoDatasetManager()

    if args.list:
        manager.list_available_datasets()
        return

    try:
        logger.info("开始下载和处理加密货币数据集...")
        processed_file = manager.setup_dataset(args.dataset)

        if processed_file:
            logger.info("✅ 数据集设置成功!")
            logger.info(f"📁 数据文件: {processed_file}")
            logger.info("")
            logger.info("现在可以使用这个数据集来验证您的交易策略了！")
            logger.info("运行示例:")
            logger.info("python evaluate_kaggle_dataset.py --dataset processed_crypto_data.csv")

    except Exception as e:
        logger.error(f"❌ 数据集设置失败: {e}")
        logger.info("")
        logger.info("可能的解决方案:")
        logger.info("1. 安装Kaggle: pip install kaggle")
        logger.info("2. 设置Kaggle API密钥: https://www.kaggle.com/account")
        logger.info("3. 或者手动下载数据集到 data/kaggle_crypto/ 目录")


if __name__ == "__main__":
    main()
