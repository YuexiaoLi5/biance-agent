from __future__ import annotations

from typing import Optional
from telegram import Bot
from ..config import settings


class TelegramManager:
    def __init__(self, token: Optional[str] = None, default_chat_id: Optional[str] = None):
        self.bot = Bot(token=token or (settings.telegram_bot_token or ""))
        self.default_chat_id = default_chat_id or settings.telegram_chat_id

    async def send_message(self, text: str, chat_id: Optional[str] = None, parse_mode: Optional[str] = None):
        target = chat_id or self.default_chat_id
        if not target:
            return
        await self.bot.send_message(chat_id=target, text=text, parse_mode=parse_mode)


