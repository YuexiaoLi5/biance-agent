"""
交易 Agent 使用示例

演示如何使用基于 ReAct 框架的交易 Agent 进行感知-规划-执行循环
"""

import asyncio
import logging
from .agent_factory import create_trading_agent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main():
    """主函数：演示 Agent 使用"""
    
    # 1. 创建交易 Agent（模拟模式）
    agent = create_trading_agent(
        dry_run=True,  # 模拟交易模式
        auto_trading=False,  # 手动触发
        symbols=["BTCUSDT", "ETHUSDT"]
    )
    
    logger.info("=" * 50)
    logger.info("交易 Agent 初始化完成")
    logger.info("=" * 50)
    
    # 2. 激活策略
    agent.activate_strategy("SMA_Strategy")
    logger.info("\n策略已激活: SMA_Strategy\n")
    
    # 3. 运行一个完整的感知-规划-执行循环
    logger.info("开始运行感知-规划-执行循环...")
    result = await agent.run_cycle(symbol="BTCUSDT")
    
    logger.info("\n" + "=" * 50)
    logger.info("循环执行结果:")
    logger.info("=" * 50)
    logger.info(f"成功: {result.get('success')}")
    
    if result.get("observation"):
        obs = result["observation"]
        logger.info(f"观察结果: 价格={obs.get('price')}, 价格变化={obs.get('price_change', 0)*100:.2f}%")
    
    if result.get("plan"):
        plan = result["plan"]
        logger.info(f"规划结果: 信心度={plan.get('confidence')}, 动作数={len(plan.get('actions', []))}")
        logger.info(f"思考过程: {plan.get('reasoning', '')[:200]}...")
    
    if result.get("execution_result"):
        exec_result = result["execution_result"]
        logger.info(f"执行结果: 成功={exec_result.get('success')}, 错误数={len(exec_result.get('errors', []))}")
        if exec_result.get("feedback"):
            logger.info(f"环境反馈: {exec_result['feedback']}")
    
    # 4. 演示多轮循环
    logger.info("\n" + "=" * 50)
    logger.info("运行多轮循环...")
    logger.info("=" * 50)
    
    for i in range(3):
        logger.info(f"\n--- 第 {i+1} 轮循环 ---")
        result = await agent.run_cycle(symbol="BTCUSDT")
        logger.info(f"第 {i+1} 轮: {'成功' if result.get('success') else '失败'}")
        await asyncio.sleep(1)  # 短暂延迟
    
    # 5. 切换策略
    logger.info("\n" + "=" * 50)
    logger.info("切换策略...")
    logger.info("=" * 50)
    
    agent.deactivate_strategy()
    agent.activate_strategy("RSI_Strategy")
    logger.info("已切换到 RSI_Strategy")
    
    # 6. 运行一轮新的循环
    result = await agent.run_cycle(symbol="ETHUSDT")
    logger.info(f"新策略执行结果: {'成功' if result.get('success') else '失败'}")
    
    logger.info("\n" + "=" * 50)
    logger.info("示例完成")
    logger.info("=" * 50)


if __name__ == "__main__":
    asyncio.run(main())

