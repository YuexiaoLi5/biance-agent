#!/usr/bin/env python3
"""
数据感知器

负责从原始市场数据计算技术指标，构建完整的观察状态供Agent分析。
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


class DataObserver:
    """数据感知器：将原始市场数据转换为Agent可用的观察状态"""

    def __init__(self, lookback_periods: int = 50):
        """
        初始化数据感知器

        Args:
            lookback_periods: 回望期数，用于计算指标
        """
        self.lookback_periods = lookback_periods

    def observe_market(self,
                      market_data: pd.DataFrame,
                      current_timestamp: datetime,
                      symbol: str,
                      position_info: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        观察市场状态，计算技术指标

        Args:
            market_data: 完整市场数据DataFrame
            current_timestamp: 当前时间戳
            symbol: 交易对符号
            position_info: 当前持仓信息（可选）

        Returns:
            完整的观察状态字典
        """
        try:
            # 获取当前时间点之前的所有数据
            # 确保时间戳格式一致
            if isinstance(current_timestamp, str):
                current_ts = pd.to_datetime(current_timestamp)
            else:
                current_ts = current_timestamp

            historical_data = market_data[pd.to_datetime(market_data['timestamp']) <= current_ts]

            if len(historical_data) < 10:
                # 数据不足，返回基本观察
                return self._create_basic_observation(market_data, current_timestamp, symbol, position_info)

            # 计算技术指标
            indicators = self._calculate_technical_indicators(historical_data)

            # 获取当前市场状态
            current_data = historical_data.iloc[-1] if len(historical_data) > 0 else market_data.iloc[0]

            # 构建观察状态
            observation = {
                'timestamp': current_timestamp.isoformat(),
                'symbol': symbol,
                'current_price': float(current_data['close']),
                'market_status': self._analyze_market_status(historical_data, indicators),
                'technical_indicators': indicators,
                'price_action': self._analyze_price_action(historical_data),
                'volume_analysis': self._analyze_volume(historical_data),
                'trend_analysis': self._analyze_trend(historical_data, indicators),
                'risk_metrics': self._calculate_risk_metrics(historical_data),
                'data_quality': {
                    'available_periods': len(historical_data),
                    'indicators_calculated': len(indicators) > 0,
                    'timestamp_current': current_timestamp.isoformat()
                }
            }

            # 添加持仓信息
            if position_info:
                observation['position'] = position_info

            return observation

        except Exception as e:
            logger.error(f"市场观察失败: {e}")
            return self._create_basic_observation(market_data, current_timestamp, symbol, position_info)

    def _calculate_technical_indicators(self, data: pd.DataFrame) -> Dict[str, Any]:
        """计算技术指标"""
        indicators = {}

        try:
            closes = data['close'].values
            highs = data['high'].values
            lows = data['low'].values
            volumes = data['volume'].values

            # 移动平均线
            if len(closes) >= 5:
                indicators['MA5'] = float(np.mean(closes[-5:]))
            if len(closes) >= 10:
                indicators['MA10'] = float(np.mean(closes[-10:]))
            if len(closes) >= 20:
                indicators['MA20'] = float(np.mean(closes[-20:]))
            if len(closes) >= 50:
                indicators['MA50'] = float(np.mean(closes[-50:]))

            # RSI指标
            if len(closes) >= 14:
                indicators['RSI'] = self._calculate_rsi(closes, 14)

            # MACD
            if len(closes) >= 26:
                macd_result = self._calculate_macd(closes)
                indicators.update(macd_result)

            # 布林带
            if len(closes) >= 20:
                bb_result = self._calculate_bollinger_bands(closes, 20)
                indicators.update(bb_result)

            # 动量指标
            if len(closes) >= 10:
                indicators['momentum'] = float((closes[-1] - closes[-10]) / closes[-10] * 100)

            # 波动率
            if len(closes) >= 20:
                returns = np.diff(np.log(closes[-20:]))
                indicators['volatility'] = float(np.std(returns) * np.sqrt(252) * 100)  # 年化波动率

        except Exception as e:
            logger.warning(f"技术指标计算失败: {e}")

        return indicators

    def _calculate_rsi(self, prices: np.ndarray, period: int = 14) -> float:
        """计算RSI指标"""
        try:
            deltas = np.diff(prices)
            gains = np.where(deltas > 0, deltas, 0)
            losses = np.where(deltas < 0, -deltas, 0)

            avg_gain = np.mean(gains[-period:])
            avg_loss = np.mean(losses[-period:])

            if avg_loss == 0:
                return 100.0

            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))

            return float(rsi)
        except:
            return 50.0  # 中性值

    def _calculate_macd(self, prices: np.ndarray) -> Dict[str, float]:
        """计算MACD指标"""
        try:
            # 简化的MACD计算
            ema12 = self._calculate_ema(prices, 12)
            ema26 = self._calculate_ema(prices, 26)

            macd = ema12 - ema26
            signal = self._calculate_ema(np.array([macd]), 9)[0] if len(prices) > 26 else 0
            histogram = macd - signal

            return {
                'MACD': float(macd),
                'MACD_signal': float(signal),
                'MACD_histogram': float(histogram)
            }
        except:
            return {'MACD': 0.0, 'MACD_signal': 0.0, 'MACD_histogram': 0.0}

    def _calculate_ema(self, prices: np.ndarray, period: int) -> np.ndarray:
        """计算指数移动平均"""
        if len(prices) < period:
            return np.array([np.mean(prices)])

        multiplier = 2 / (period + 1)
        ema = np.zeros_like(prices)
        ema[0] = prices[0]

        for i in range(1, len(prices)):
            ema[i] = (prices[i] * multiplier) + (ema[i-1] * (1 - multiplier))

        return ema

    def _calculate_bollinger_bands(self, prices: np.ndarray, period: int = 20) -> Dict[str, float]:
        """计算布林带"""
        try:
            if len(prices) < period:
                return {'BB_upper': prices[-1], 'BB_middle': prices[-1], 'BB_lower': prices[-1]}

            sma = np.mean(prices[-period:])
            std = np.std(prices[-period:])

            return {
                'BB_upper': float(sma + 2 * std),
                'BB_middle': float(sma),
                'BB_lower': float(sma - 2 * std)
            }
        except:
            return {'BB_upper': prices[-1], 'BB_middle': prices[-1], 'BB_lower': prices[-1]}

    def _analyze_market_status(self, data: pd.DataFrame, indicators: Dict[str, Any]) -> Dict[str, Any]:
        """分析市场整体状态"""
        try:
            current_price = data['close'].iloc[-1]

            status = {
                'trend': 'sideways',  # sideways, uptrend, downtrend
                'strength': 'neutral',  # weak, neutral, strong
                'volatility': 'normal',  # low, normal, high
                'momentum': 'neutral'  # bearish, neutral, bullish
            }

            # 趋势分析
            if 'MA5' in indicators and 'MA20' in indicators:
                ma5 = indicators['MA5']
                ma20 = indicators['MA20']
                if current_price > ma5 > ma20:
                    status['trend'] = 'uptrend'
                elif current_price < ma5 < ma20:
                    status['trend'] = 'downtrend'

            # 动量分析
            if 'momentum' in indicators:
                momentum = indicators['momentum']
                if momentum > 2:
                    status['momentum'] = 'bullish'
                elif momentum < -2:
                    status['momentum'] = 'bearish'

            # 波动率分析
            if 'volatility' in indicators:
                vol = indicators['volatility']
                if vol > 50:
                    status['volatility'] = 'high'
                elif vol < 20:
                    status['volatility'] = 'low'

            return status

        except Exception as e:
            logger.warning(f"市场状态分析失败: {e}")
            return {'trend': 'unknown', 'strength': 'unknown', 'volatility': 'unknown', 'momentum': 'unknown'}

    def _analyze_price_action(self, data: pd.DataFrame) -> Dict[str, Any]:
        """分析价格行为"""
        try:
            recent_prices = data['close'].tail(10).values

            analysis = {
                'recent_high': float(np.max(recent_prices)),
                'recent_low': float(np.min(recent_prices)),
                'price_change_1d': float((recent_prices[-1] - recent_prices[-2]) / recent_prices[-2] * 100) if len(recent_prices) > 1 else 0,
                'price_change_5d': float((recent_prices[-1] - recent_prices[0]) / recent_prices[0] * 100) if len(recent_prices) >= 5 else 0,
            }

            return analysis

        except Exception as e:
            logger.warning(f"价格行为分析失败: {e}")
            return {}

    def _analyze_volume(self, data: pd.DataFrame) -> Dict[str, Any]:
        """分析成交量"""
        try:
            volumes = data['volume'].tail(20).values

            analysis = {
                'avg_volume': float(np.mean(volumes)),
                'current_volume': float(volumes[-1]),
                'volume_trend': 'stable'  # increasing, decreasing, stable
            }

            # 成交量趋势
            if len(volumes) >= 10:
                recent_avg = np.mean(volumes[-5:])
                previous_avg = np.mean(volumes[-10:-5])
                if recent_avg > previous_avg * 1.2:
                    analysis['volume_trend'] = 'increasing'
                elif recent_avg < previous_avg * 0.8:
                    analysis['volume_trend'] = 'decreasing'

            return analysis

        except Exception as e:
            logger.warning(f"成交量分析失败: {e}")
            return {}

    def _analyze_trend(self, data: pd.DataFrame, indicators: Dict[str, Any]) -> Dict[str, Any]:
        """分析趋势"""
        try:
            trend_analysis = {
                'primary_trend': 'sideways',  # long-term trend
                'intermediate_trend': 'sideways',  # medium-term trend
                'short_trend': 'sideways',  # short-term trend
                'trend_strength': 0.0  # 0-1 scale
            }

            # 基于移动平均线判断趋势
            if all(key in indicators for key in ['MA5', 'MA10', 'MA20']):
                ma5, ma10, ma20 = indicators['MA5'], indicators['MA10'], indicators['MA20']
                current_price = data['close'].iloc[-1]

                # 多头排列
                if current_price > ma5 > ma10 > ma20:
                    trend_analysis['primary_trend'] = 'bullish'
                    trend_analysis['intermediate_trend'] = 'bullish'
                    trend_analysis['short_trend'] = 'bullish'
                    trend_analysis['trend_strength'] = 0.8
                # 空头排列
                elif current_price < ma5 < ma10 < ma20:
                    trend_analysis['primary_trend'] = 'bearish'
                    trend_analysis['intermediate_trend'] = 'bearish'
                    trend_analysis['short_trend'] = 'bearish'
                    trend_analysis['trend_strength'] = 0.8

            return trend_analysis

        except Exception as e:
            logger.warning(f"趋势分析失败: {e}")
            return {}

    def _calculate_risk_metrics(self, data: pd.DataFrame) -> Dict[str, Any]:
        """计算风险指标"""
        try:
            prices = data['close'].values
            returns = np.diff(np.log(prices))

            risk_metrics = {
                'sharpe_ratio': 0.0,
                'max_drawdown': 0.0,
                'volatility': float(np.std(returns) * np.sqrt(252) * 100) if len(returns) > 0 else 0,
                'var_95': 0.0  # Value at Risk 95%
            }

            # 简化的最大回撤计算
            if len(prices) > 10:
                peak = prices[0]
                max_drawdown = 0

                for price in prices:
                    if price > peak:
                        peak = price
                    drawdown = (peak - price) / peak
                    max_drawdown = max(max_drawdown, drawdown)

                risk_metrics['max_drawdown'] = float(max_drawdown * 100)

            return risk_metrics

        except Exception as e:
            logger.warning(f"风险指标计算失败: {e}")
            return {}

    def _create_basic_observation(self, market_data: pd.DataFrame,
                                current_timestamp: datetime,
                                symbol: str,
                                position_info: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """创建基本的观察状态（当数据不足时）"""
        try:
            # 找到最接近当前时间的可用数据
            # 确保时间戳格式一致
            if isinstance(current_timestamp, str):
                current_ts = pd.to_datetime(current_timestamp)
            else:
                current_ts = current_timestamp

            available_data = market_data[pd.to_datetime(market_data['timestamp']) <= current_ts]
            if len(available_data) > 0:
                current_data = available_data.iloc[-1]
                current_price = float(current_data['close'])
            else:
                # 使用第一条数据
                current_data = market_data.iloc[0]
                current_price = float(current_data['close'])

            observation = {
                'timestamp': current_timestamp.isoformat(),
                'symbol': symbol,
                'current_price': current_price,
                'market_status': {'trend': 'unknown', 'strength': 'unknown', 'volatility': 'unknown', 'momentum': 'unknown'},
                'technical_indicators': {},
                'price_action': {},
                'volume_analysis': {},
                'trend_analysis': {},
                'risk_metrics': {},
                'data_quality': {
                    'available_periods': len(available_data),
                    'indicators_calculated': False,
                    'timestamp_current': current_timestamp.isoformat(),
                    'warning': '数据不足，无法计算完整技术指标'
                }
            }

            if position_info:
                observation['position'] = position_info

            return observation

        except Exception as e:
            logger.error(f"创建基本观察失败: {e}")
            return {
                'timestamp': current_timestamp.isoformat(),
                'symbol': symbol,
                'error': '无法创建观察状态',
                'data_quality': {'error': str(e)}
            }
