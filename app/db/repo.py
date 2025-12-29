from __future__ import annotations

from typing import Any


class InMemoryRepo:
    def __init__(self):
        self.subscriptions: dict[str, dict[str, Any]] = {}

    def add_subscription(self, user_id: str, symbols: list[str]):
        self.subscriptions[user_id] = {"symbols": symbols}

    def get_subscription(self, user_id: str) -> dict[str, Any] | None:
        return self.subscriptions.get(user_id)


