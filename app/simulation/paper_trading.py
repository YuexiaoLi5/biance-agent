#!/usr/bin/env python3
"""
虚拟货币交易模拟器

提供完全虚拟的交易环境，用于测试Agent表现而不使用真实资金。
支持多种模拟模式：回测、实盘模拟、强化学习训练等。
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
import pandas as pd
import numpy as np
from decimal import Decimal, ROUND_DOWN

logger = logging.getLogger(__name__)


class OrderType(Enum):
    """订单类型"""
    MARKET = "market"
    LIMIT = "limit"
    STOP_LOSS = "stop_loss"
    TAKE_PROFIT = "take_profit"


class OrderSide(Enum):
    """订单方向"""
    BUY = "buy"
    SELL = "sell"


class OrderStatus(Enum):
    """订单状态"""
    PENDING = "pending"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    PARTIAL = "partial"


@dataclass
class SimulatedOrder:
    """模拟订单"""
    order_id: str
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: Decimal
    price: Optional[Decimal] = None
    status: OrderStatus = OrderStatus.PENDING
    timestamp: datetime = field(default_factory=datetime.now)
    filled_quantity: Decimal = Decimal('0')
    filled_price: Optional[Decimal] = None
    fees: Decimal = Decimal('0')

    # 杠杆交易支持
    leverage: Decimal = Decimal('1')  # 杠杆倍数
    take_profit_price: Optional[Decimal] = None  # 止盈价格
    stop_loss_price: Optional[Decimal] = None    # 止损价格

    @property
    def remaining_quantity(self) -> Decimal:
        """剩余数量"""
        return self.quantity - self.filled_quantity

    @property
    def is_completed(self) -> bool:
        """是否完成"""
        return self.status in [OrderStatus.FILLED, OrderStatus.CANCELLED, OrderStatus.REJECTED]

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'order_id': self.order_id,
            'symbol': self.symbol,
            'side': self.side.value,
            'order_type': self.order_type.value,
            'quantity': float(self.quantity),
            'price': float(self.price) if self.price else None,
            'status': self.status.value,
            'timestamp': self.timestamp.isoformat(),
            'filled_quantity': float(self.filled_quantity),
            'filled_price': float(self.filled_price) if self.filled_price else None,
            'fees': float(self.fees)
        }


@dataclass
class Position:
    """持仓信息"""
    symbol: str
    quantity: Decimal
    avg_price: Decimal
    current_price: Decimal
    unrealized_pnl: Decimal = Decimal('0')
    realized_pnl: Decimal = Decimal('0')
    take_profit_price: Optional[Decimal] = None
    stop_loss_price: Optional[Decimal] = None
    leverage: Decimal = Decimal('1.0')

    @property
    def market_value(self) -> Decimal:
        """市值"""
        return self.quantity * self.current_price

    @property
    def total_pnl(self) -> Decimal:
        """总盈亏"""
        return self.unrealized_pnl + self.realized_pnl

    def update_unrealized_pnl(self, current_price: Decimal):
        """更新未实现盈亏"""
        self.current_price = current_price
        if self.quantity > 0:
            self.unrealized_pnl = (current_price - self.avg_price) * self.quantity
        elif self.quantity < 0:
            self.unrealized_pnl = (self.avg_price - current_price) * abs(self.quantity)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'symbol': self.symbol,
            'quantity': float(self.quantity),
            'avg_price': float(self.avg_price),
            'current_price': float(self.current_price),
            'unrealized_pnl': float(self.unrealized_pnl),
            'realized_pnl': float(self.realized_pnl),
            'market_value': float(self.market_value),
            'total_pnl': float(self.total_pnl)
        }


@dataclass
class AccountBalance:
    """账户余额"""
    total_balance: Decimal = Decimal('10000')  # 初始资金10000 USDT
    available_balance: Decimal = Decimal('10000')
    margin_used: Decimal = Decimal('0')

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'total_balance': float(self.total_balance),
            'available_balance': float(self.available_balance),
            'margin_used': float(self.margin_used),
            'margin_available': float(self.available_balance)
        }


class PaperTradingEngine:
    """
    虚拟交易引擎

    模拟真实交易环境，支持：
    - 市价单、限价单
    - 止损单、止盈单
    - 持仓管理
    - 资金管理
    - 交易费用
    - 滑点模拟
    """

    def __init__(self,
                 initial_balance: float = 10000.0,
                 fee_rate: float = 0.001,  # 0.1% 交易手续费
                 slippage_rate: float = 0.0005,  # 0.05% 滑点
                 max_leverage: float = 1.0):  # 默认无杠杆

        self.balance = AccountBalance(
            total_balance=Decimal(str(initial_balance)),
            available_balance=Decimal(str(initial_balance))
        )

        self.fee_rate = Decimal(str(fee_rate))
        self.slippage_rate = Decimal(str(slippage_rate))
        self.max_leverage = Decimal(str(max_leverage))

        self.positions: Dict[str, Position] = {}
        self.orders: Dict[str, SimulatedOrder] = {}
        self.order_history: List[SimulatedOrder] = []
        self.trade_history: List[Dict[str, Any]] = []

        self.current_timestamp = datetime.now()
        self.order_counter = 0

        # 市场数据缓存
        self.market_data: Dict[str, pd.DataFrame] = {}

        logger.info("🎯 虚拟交易引擎初始化完成")
        logger.info(f"💰 初始资金: ${initial_balance}")
        logger.info(f"💸 手续费率: {fee_rate * 100}%")
        logger.info(f"🎲 滑点率: {slippage_rate * 100}%")
        logger.info(f"⚡ 最大杠杆: {max_leverage}x")

    def load_market_data(self, symbol: str, data: pd.DataFrame):
        """
        加载市场数据

        Args:
            symbol: 交易对符号
            data: 包含OHLCV数据的DataFrame
        """
        required_columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        if not all(col in data.columns for col in required_columns):
            raise ValueError(f"市场数据缺少必要列: {required_columns}")

        self.market_data[symbol] = data.copy()
        self.market_data[symbol]['timestamp'] = pd.to_datetime(self.market_data[symbol]['timestamp'])
        self.market_data[symbol] = self.market_data[symbol].sort_values('timestamp').reset_index(drop=True)

        logger.info(f"📊 加载 {symbol} 市场数据: {len(data)} 条记录")
        logger.info(f"🕐 时间范围: {data['timestamp'].min()} 至 {data['timestamp'].max()}")

    def set_current_time(self, timestamp):
        """设置当前时间（用于回测）"""
        if isinstance(timestamp, str):
            from datetime import datetime
            self.current_timestamp = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
        else:
            self.current_timestamp = timestamp

    def get_current_price(self, symbol: str) -> Optional[Decimal]:
        """获取当前价格"""
        if symbol not in self.market_data:
            return None

        # 找到当前时间点或最近的价格
        data = self.market_data[symbol]
        mask = data['timestamp'] <= self.current_timestamp

        if mask.any():
            latest_data = data[mask].iloc[-1]
            return Decimal(str(latest_data['close']))

        return None

    def create_order(self,
                    symbol: str,
                    side: OrderSide,
                    quantity: float,
                    order_type: OrderType = OrderType.MARKET,
                    price: Optional[float] = None,
                    leverage: float = 1.0,
                    take_profit_price: Optional[float] = None,
                    stop_loss_price: Optional[float] = None) -> str:
        """
        创建订单

        Args:
            symbol: 交易对
            side: 买卖方向
            quantity: 数量
            order_type: 订单类型
            price: 价格（限价单必填）

        Returns:
            订单ID
        """
        self.order_counter += 1
        order_id = f"order_{self.order_counter}"

        # 验证订单参数
        if order_type == OrderType.LIMIT and price is None:
            raise ValueError("限价单必须指定价格")

        if quantity <= 0:
            raise ValueError("数量必须大于0")

        order = SimulatedOrder(
            order_id=order_id,
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=Decimal(str(quantity)),
            price=Decimal(str(price)) if price else None,
            timestamp=self.current_timestamp,
            leverage=Decimal(str(leverage)),
            take_profit_price=Decimal(str(take_profit_price)) if take_profit_price else None,
            stop_loss_price=Decimal(str(stop_loss_price)) if stop_loss_price else None
        )

        self.orders[order_id] = order

        logger.info(f"📝 创建订单: {order_id} - {side.value.upper()} {quantity} {symbol} @ {order_type.value}")

        return order_id

    def execute_order(self, order_id: str) -> bool:
        """
        执行订单

        Args:
            order_id: 订单ID

        Returns:
            是否执行成功
        """
        if order_id not in self.orders:
            logger.error(f"订单不存在: {order_id}")
            return False

        order = self.orders[order_id]

        if order.is_completed:
            logger.warning(f"订单已完成: {order_id}")
            return False

        current_price = self.get_current_price(order.symbol)
        if not current_price:
            logger.error(f"无法获取 {order.symbol} 当前价格")
            return False

        # 计算执行价格（考虑滑点）
        execution_price = self._calculate_execution_price(order, current_price)

        # 验证资金是否足够
        if not self._validate_order(order, execution_price):
            order.status = OrderStatus.REJECTED
            logger.warning(f"订单被拒绝（资金不足）: {order_id}")
            return False

        # 执行订单
        filled_quantity = order.remaining_quantity
        order_value = filled_quantity * execution_price

        # 杠杆交易：调整所需保证金
        margin_required = order_value / order.leverage
        fees = margin_required * self.fee_rate  # 手续费基于保证金

        order.filled_quantity = filled_quantity
        order.filled_price = execution_price
        order.fees = fees
        order.status = OrderStatus.FILLED

        # 更新账户余额（杠杆交易）
        if order.side == OrderSide.BUY:
            # 买入：使用杠杆，只需要部分保证金
            self.balance.available_balance -= (margin_required + fees)
            self.balance.margin_used += margin_required
        else:
            # 卖出：释放保证金
            self.balance.available_balance += (margin_required - fees)
            self.balance.margin_used -= margin_required

        # 更新持仓
        self._update_position(order, execution_price, order.take_profit_price, order.stop_loss_price)

        # 检查止盈止损（如果设置了的话）
        if order.take_profit_price or order.stop_loss_price:
            self._check_stop_orders(order)

        # 记录账户状态变化
        account_snapshot = {
            'timestamp': self.current_timestamp,
            'event': 'trade_executed',
            'order_id': order_id,
            'symbol': order.symbol,
            'side': order.side.value,
            'quantity': float(filled_quantity),
            'price': float(execution_price),
            'fees': float(fees),
            'margin_required': float(margin_required),
            'leverage': float(order.leverage),
            'before_balance': {
                'available_balance': float(self.balance.available_balance - (margin_required + fees)),
                'margin_used': float(self.balance.margin_used),
                'total_balance': float(self.balance.total_balance)
            },
            'after_balance': {
                'available_balance': float(self.balance.available_balance),
                'margin_used': float(self.balance.margin_used),
                'total_balance': float(self.balance.total_balance)
            },
            'pnl': 0.0  # 暂时设为0，稍后在_update_position中计算
        }

        # 将账户快照添加到交易历史中（扩展信息）
        if not hasattr(self, 'account_history'):
            self.account_history = []
        self.account_history.append(account_snapshot)

        # 记录交易历史
        trade_record = {
            'timestamp': self.current_timestamp,
            'order_id': order_id,
            'symbol': order.symbol,
            'side': order.side.value,
            'quantity': float(filled_quantity),
            'price': float(execution_price),
            'fees': float(fees),
            'total_value': float(order_value)
        }
        self.trade_history.append(trade_record)

        self.order_history.append(order)

        logger.info(f"✅ 交易执行成功: {order_id} - {order.side.value.upper()} {float(filled_quantity)} {order.symbol} @ ${float(execution_price):.2f}")
        return True

    def _check_all_stop_orders(self, current_price: Decimal):
        """检查所有持仓的止盈止损条件"""
        positions_to_close = []

        for symbol, position in self.positions.items():
            if position.take_profit_price and current_price >= position.take_profit_price:
                # 止盈触发
                positions_to_close.append((symbol, position, "止盈"))
                logger.info(f"🎯 止盈触发: {symbol} @ ${float(current_price)} >= ${float(position.take_profit_price)}")

            elif position.stop_loss_price and current_price <= position.stop_loss_price:
                # 止损触发
                positions_to_close.append((symbol, position, "止损"))
                logger.info(f"🛑 止损触发: {symbol} @ ${float(current_price)} <= ${float(position.stop_loss_price)}")

        # 执行止盈止损平仓
        for symbol, position, reason in positions_to_close:
            try:
                # 创建市场卖出订单（止盈止损）
                stop_order = SimulatedOrder(
                    order_id=f"STOP_{self.order_counter}",
                    symbol=symbol,
                    side=OrderSide.SELL,
                    order_type=OrderType.MARKET,
                    quantity=position.quantity,
                    price=current_price,  # 当前价格
                    timestamp=self.current_timestamp,
                    leverage=position.leverage
                )
                self.order_counter += 1

                # 执行订单
                self.execute_order(stop_order)
                logger.info(f"🔄 {reason}平仓: {symbol} - {float(position.quantity)} 单位")

            except Exception as e:
                logger.error(f"❌ {reason}平仓失败 {symbol}: {e}")

    def _calculate_execution_price(self, order: SimulatedOrder, current_price: Decimal) -> Decimal:
        """计算执行价格（考虑滑点）"""
        if order.order_type == OrderType.MARKET:
            # 市价单：当前价格 ± 滑点
            slippage = current_price * self.slippage_rate
            if order.side == OrderSide.BUY:
                return current_price + slippage
            else:
                return current_price - slippage

        elif order.order_type == OrderType.LIMIT:
            # 限价单：使用指定价格（简化处理，实际应该检查是否能成交）
            return order.price

        return current_price

    def _check_stop_orders(self, order: SimulatedOrder):
        """检查和执行止盈止损订单"""
        if order.symbol not in self.positions:
            return

        position = self.positions[order.symbol]
        current_price = self.get_current_price(order.symbol)

        # 检查止损
        if order.stop_loss_price:
            if order.side == OrderSide.BUY and current_price <= order.stop_loss_price:
                # 多头止损：价格跌破止损价
                logger.info(f"🛑 触发多头止损: {order.symbol} @ {current_price} <= {order.stop_loss_price}")
                self._close_position_for_stop(order.symbol, current_price, "stop_loss")
            elif order.side == OrderSide.SELL and current_price >= order.stop_loss_price:
                # 空头止损：价格涨破止损价
                logger.info(f"🛑 触发空头止损: {order.symbol} @ {current_price} >= {order.stop_loss_price}")
                self._close_position_for_stop(order.symbol, current_price, "stop_loss")

        # 检查止盈
        if order.take_profit_price:
            if order.side == OrderSide.BUY and current_price >= order.take_profit_price:
                # 多头止盈：价格涨破止盈价
                logger.info(f"🎯 触发多头止盈: {order.symbol} @ {current_price} >= {order.take_profit_price}")
                self._close_position_for_stop(order.symbol, current_price, "take_profit")
            elif order.side == OrderSide.SELL and current_price <= order.take_profit_price:
                # 空头止盈：价格跌破止盈价
                logger.info(f"🎯 触发空头止盈: {order.symbol} @ {current_price} <= {order.take_profit_price}")
                self._close_position_for_stop(order.symbol, current_price, "take_profit")

    def _close_position_for_stop(self, symbol: str, close_price: Decimal, reason: str):
        """因止盈止损关闭持仓"""
        if symbol not in self.positions:
            return

        position = self.positions[symbol]

        # 计算平仓价值
        close_value = position.quantity * close_price
        pnl = (close_value - position.total_cost) * (1 if position.side == OrderSide.BUY else -1)

        # 释放保证金
        self.balance.margin_used -= position.margin_used
        self.balance.available_balance += (position.margin_used + pnl)

        # 记录平仓
        logger.info(f"🔒 {reason}平仓: {symbol} {position.quantity} @ {close_price}, PNL: ${pnl:.2f}")

        # 移除持仓
        del self.positions[symbol]

    def _validate_order(self, order: SimulatedOrder, execution_price: Decimal) -> bool:
        """验证订单是否可以执行"""
        order_value = order.remaining_quantity * execution_price

        # 杠杆交易：只需要保证金
        margin_required = order_value / order.leverage
        fees = margin_required * self.fee_rate

        if order.side == OrderSide.BUY:
            required_balance = margin_required + fees
            return self.balance.available_balance >= required_balance
        else:
            # 卖单需要有足够的持仓
            if order.symbol not in self.positions:
                return False
            position = self.positions[order.symbol]
            return position.quantity >= order.remaining_quantity

        return True

    def _update_position(self, order: SimulatedOrder, execution_price: Decimal,
                        take_profit_price: Optional[Decimal] = None,
                        stop_loss_price: Optional[Decimal] = None):
        """更新持仓"""
        symbol = order.symbol
        quantity = order.filled_quantity
        price = execution_price

        if symbol not in self.positions:
            self.positions[symbol] = Position(
                symbol=symbol,
                quantity=Decimal('0'),
                avg_price=Decimal('0'),
                current_price=price,
                take_profit_price=take_profit_price,
                stop_loss_price=stop_loss_price,
                leverage=order.leverage
            )

        position = self.positions[symbol]

        if order.side == OrderSide.BUY:
            # 计算新的平均价格
            total_quantity = position.quantity + quantity
            if total_quantity > 0:
                total_value = (position.quantity * position.avg_price) + (quantity * price)
                position.avg_price = total_value / total_quantity
            position.quantity = total_quantity

        else:  # SELL
            # 计算已实现盈亏
            if position.quantity > 0:
                realized_pnl = (price - position.avg_price) * min(quantity, position.quantity)
                position.realized_pnl += realized_pnl

            position.quantity -= quantity

            # 如果持仓为0，清空平均价格
            if position.quantity == 0:
                position.avg_price = Decimal('0')

        position.update_unrealized_pnl(price)

    def cancel_order(self, order_id: str) -> bool:
        """取消订单"""
        if order_id not in self.orders:
            return False

        order = self.orders[order_id]
        if order.is_completed:
            return False

        order.status = OrderStatus.CANCELLED
        logger.info(f"❌ 取消订单: {order_id}")
        return True

    def get_account_summary(self) -> Dict[str, Any]:
        """获取账户汇总信息"""
        # 更新所有持仓的未实现盈亏
        total_unrealized_pnl = Decimal('0')
        total_realized_pnl = Decimal('0')

        for position in self.positions.values():
            current_price = self.get_current_price(position.symbol) or position.current_price
            position.update_unrealized_pnl(current_price)
            total_unrealized_pnl += position.unrealized_pnl
            total_realized_pnl += position.realized_pnl

        # 计算总资产
        total_asset_value = self.balance.available_balance + self.balance.margin_used + total_unrealized_pnl

        return {
            'timestamp': self.current_timestamp.isoformat(),
            'balance': self.balance.to_dict(),
            'positions': {k: v.to_dict() for k, v in self.positions.items()},
            'performance': {
                'total_pnl': float(total_realized_pnl + total_unrealized_pnl),
                'realized_pnl': float(total_realized_pnl),
                'unrealized_pnl': float(total_unrealized_pnl),
                'total_asset_value': float(total_asset_value),
                'initial_balance': float(self.balance.total_balance),
                'pnl_percentage': float((total_asset_value / self.balance.total_balance - 1) * 100),
                'total_trades': len(self.trade_history),
                'win_rate': self._calculate_win_rate()
            },
            'orders': {
                'pending': len([o for o in self.orders.values() if o.status == OrderStatus.PENDING]),
                'total': len(self.orders)
            }
        }

    def _calculate_win_rate(self) -> float:
        """计算胜率"""
        if not self.trade_history:
            return 0.0

        profitable_trades = 0
        total_closed_trades = 0

        # 简单计算：比较买入和卖出的价格差
        buy_trades = {}
        for trade in self.trade_history:
            if trade['side'] == 'buy':
                buy_trades[trade['order_id']] = trade
            elif trade['side'] == 'sell' and trade['order_id'] in buy_trades:
                buy_trade = buy_trades[trade['order_id']]
                if trade['price'] > buy_trade['price']:
                    profitable_trades += 1
                total_closed_trades += 1
                del buy_trades[trade['order_id']]

        return (profitable_trades / max(total_closed_trades, 1)) * 100

    def reset(self):
        """重置模拟器"""
        self.balance = AccountBalance(
            total_balance=self.balance.total_balance,
            available_balance=self.balance.total_balance
        )
        self.positions.clear()
        self.orders.clear()
        self.order_history.clear()
        self.trade_history.clear()
        self.order_counter = 0
        self.current_timestamp = datetime.now()

        logger.info("🔄 虚拟交易引擎已重置")

    def export_results(self, filename: str = None) -> str:
        """导出交易结果"""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"paper_trading_results_{timestamp}.json"

        results = {
            'summary': self.get_account_summary(),
            'trade_history': self.trade_history,
            'order_history': [order.to_dict() for order in self.order_history]
        }

        import json
        # 自定义JSON编码器处理datetime对象
        def datetime_handler(obj):
            if hasattr(obj, 'isoformat'):
                return obj.isoformat()
            raise TypeError(f'Object of type {type(obj)} is not JSON serializable')

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False, default=datetime_handler)

        logger.info(f"📄 交易结果已导出到: {filename}")
        return filename


class BacktestEngine:
    """回测引擎"""

    def __init__(self, paper_engine: PaperTradingEngine):
        self.paper_engine = paper_engine
        self.results = []

    async def run_backtest(self,
                          strategy_func,
                          data: pd.DataFrame,
                          symbol: str,
                          start_date: Optional[datetime] = None,
                          end_date: Optional[datetime] = None) -> Dict[str, Any]:
        """
        运行回测

        Args:
            strategy_func: 策略函数，接收当前市场状态，返回交易信号
            data: 市场数据
            symbol: 交易对
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            回测结果
        """
        logger.info(f"🏃 开始回测 {symbol}")

        # 加载数据
        self.paper_engine.load_market_data(symbol, data)

        # 设置时间范围
        if start_date:
            data = data[data['timestamp'] >= start_date]
        if end_date:
            data = data[data['timestamp'] <= end_date]

        data = data.sort_values('timestamp').reset_index(drop=True)

        # 初始化
        self.paper_engine.reset()

        # 逐条处理数据
        for i, row in data.iterrows():
            current_time = row['timestamp']
            self.paper_engine.set_current_time(current_time)

            # 获取当前市场状态
            market_state = {
                'symbol': symbol,
                'timestamp': current_time,
                'open': row['open'],
                'high': row['high'],
                'low': row['low'],
                'close': row['close'],
                'volume': row['volume'],
                'current_price': row['close']
            }

            # 检查所有持仓的止盈止损
            self.paper_engine._check_all_stop_orders(market_state['close'])

            # 执行策略
            try:
                signals = await strategy_func(market_state, self.paper_engine)

                # 处理交易信号
                if signals:
                    await self._process_signals(signals)

            except Exception as e:
                logger.error(f"策略执行错误: {e}")
                continue

            # 记录每日的账户状态
            if i % 100 == 0:  # 每100条记录记录一次
                summary = self.paper_engine.get_account_summary()
                self.results.append(summary)

            # 记录每次交易后的账户状态变化
            if hasattr(self.paper_engine, 'account_history') and self.paper_engine.account_history:
                # 获取最新的账户变化记录
                latest_change = self.paper_engine.account_history[-1]
                if latest_change['timestamp'] == self.paper_engine.current_timestamp:
                    # 添加到结果中用于详细分析
                    if 'account_changes' not in self.results[-1]:
                        self.results[-1]['account_changes'] = []
                    self.results[-1]['account_changes'].append(latest_change)

        # 最终结果
        final_summary = self.paper_engine.get_account_summary()

        logger.info("✅ 回测完成")
        logger.info(f"💰 最终资产: ${final_summary['performance']['total_asset_value']:.2f}")
        return final_summary

    async def _process_signals(self, signals: List[Dict[str, Any]]):
        """处理交易信号"""
        for signal in signals:
            try:
                order_id = self.paper_engine.create_order(
                    symbol=signal['symbol'],
                    side=OrderSide(signal['side']),
                    quantity=signal['quantity'],
                    order_type=OrderType(signal.get('order_type', 'market')),
                    price=signal.get('price'),
                    leverage=signal.get('leverage', 1.0),
                    take_profit_price=signal.get('take_profit_price'),
                    stop_loss_price=signal.get('stop_loss_price')
                )

                # 立即执行订单（简化处理）
                self.paper_engine.execute_order(order_id)

            except Exception as e:
                logger.error(f"处理交易信号失败: {e}")
                continue


# 使用示例
async def sample_strategy(market_state: Dict[str, Any], engine: PaperTradingEngine) -> List[Dict[str, Any]]:
    """
    示例策略：简单的移动平均线交叉策略

    Args:
        market_state: 当前市场状态
        engine: 交易引擎

    Returns:
        交易信号列表
    """
    signals = []

    # 获取历史数据（简化实现）
    symbol = market_state['symbol']
    current_price = market_state['close']

    # 简单的趋势判断（实际策略应该更复杂）
    # 这里只是示例，实际应该基于技术指标

    # 检查持仓
    position = engine.positions.get(symbol)
    has_position = position and position.quantity > 0

    # 简单的买入信号：价格上涨
    if not has_position and current_price > market_state.get('MA20', current_price):
        signals.append({
            'symbol': symbol,
            'side': 'buy',
            'quantity': 0.1,  # 买入0.1个单位
            'order_type': 'market'
        })

    # 简单的卖出信号：价格下跌或止盈
    elif has_position and current_price < position.avg_price * Decimal('0.95'):  # 下跌5%
        signals.append({
            'symbol': symbol,
            'side': 'sell',
            'quantity': float(position.quantity),
            'order_type': 'market'
        })

    return signals


if __name__ == "__main__":
    # 测试代码
    import sys
    import os
    sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

    async def test_paper_trading():
        """测试虚拟交易功能"""
        engine = PaperTradingEngine(initial_balance=10000)

        # 模拟一些市场数据
        dates = pd.date_range(start='2024-01-01', periods=100, freq='D')
        np.random.seed(42)

        # 生成模拟价格数据
        base_price = 50000
        prices = []
        for i in range(100):
            change = np.random.normal(0, 0.02)  # 2% 波动
            base_price *= (1 + change)
            prices.append(base_price)

        data = pd.DataFrame({
            'timestamp': dates,
            'open': prices,
            'high': [p * (1 + abs(np.random.normal(0, 0.01))) for p in prices],
            'low': [p * (1 - abs(np.random.normal(0, 0.01))) for p in prices],
            'close': prices,
            'volume': np.random.randint(1000, 10000, 100)
        })

        engine.load_market_data('BTCUSDT', data)

        # 运行回测
        backtest_engine = BacktestEngine(engine)
        results = await backtest_engine.run_backtest(
            sample_strategy,
            data,
            'BTCUSDT'
        )

        print("📊 回测结果:")
        print(f"总资产: ${results['performance']['total_asset_value']:.2f}")
        print(f"总收益率: {results['performance']['total_return']:.2f}")
        print(f"胜率: {results['performance']['win_rate']:.1f}")
        print(f"总交易次数: {results['performance']['total_trades']}")

        # 导出结果
        engine.export_results()

    asyncio.run(test_paper_trading())
