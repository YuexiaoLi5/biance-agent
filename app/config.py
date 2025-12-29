import os
from typing import Optional, List
from pydantic import BaseModel
from dotenv import load_dotenv


load_dotenv()


class Settings(BaseModel):
    binance_api_key: Optional[str] = os.getenv("BINANCE_API_KEY")
    binance_api_secret: Optional[str] = os.getenv("BINANCE_API_SECRET")

    telegram_bot_token: Optional[str] = os.getenv("TELEGRAM_BOT_TOKEN")
    telegram_chat_id: Optional[str] = os.getenv("TELEGRAM_CHAT_ID")
    telegram_webhook_secret: Optional[str] = os.getenv("TELEGRAM_WEBHOOK_SECRET")

    llm_provider: str = os.getenv("LLM_PROVIDER", "gpt")
    openai_api_key: Optional[str] = os.getenv("OPENAI_API_KEY")
    openai_base_url: Optional[str] = os.getenv("OPENAI_BASE_URL")  # 兼容 OpenAI 风格第三方（如硅基流动）
    llm_model: Optional[str] = os.getenv("LLM_MODEL")  # 可自定义模型名（如 deepseek-ai/DeepSeek-V3.2-Exp）
    dashscope_api_key: Optional[str] = os.getenv("DASHSCOPE_API_KEY")
    deepseek_api_key: Optional[str] = os.getenv("DEEPSEEK_API_KEY")

    symbols: List[str] = [s.strip() for s in os.getenv("SYMBOLS", "BTCUSDT,ETHUSDT").split(",") if s.strip()]
    scheduler_cron: str = os.getenv("SCHEDULER_CRON", "*/5 * * * *")


settings = Settings()


