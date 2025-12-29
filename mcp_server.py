#!/usr/bin/env python3
"""
DeepSeek R1 驱动的智能 MCP 服务器

启动使用 DeepSeek R1 的智能交易分析 MCP 服务器。

使用方法:
python mcp_server.py

服务器将通过 stdio 与 MCP 客户端通信，直接使用您配置的 DeepSeek R1 API。
"""

import asyncio
import logging
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from app.mcp.server import mcp_server

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


async def main():
    """主函数"""
    try:
        logger.info("启动 DeepSeek R1 智能 MCP 服务器...")
        logger.info("支持的功能:")
        logger.info("- 🧠 全面市场分析 (analyze_market_comprehensive)")
        logger.info("- 🎯 市场走势预测 (predict_market_direction)")
        logger.info("- 📊 增强市场数据 (get_market_data_enhanced)")
        logger.info("- 🤔 逐步推理分析 (reason_step_by_step)")
        logger.info("- 📋 交易计划生成 (generate_trading_plan)")
        logger.info("")
        logger.info("所有功能都由您的 DeepSeek R1 API 驱动")

        await mcp_server.run()

    except KeyboardInterrupt:
        logger.info("收到中断信号，正在关闭...")
    except Exception as e:
        logger.error(f"MCP Server 运行出错: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())

