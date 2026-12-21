"""In-memory limits and chat sessions. Correct for a single replica; restarts reset them."""

import asyncio
import secrets
import time
from collections import OrderedDict, deque
from dataclasses import dataclass, field

from agent_framework import AgentSession


class RateLimiter:
    """Sliding hourly window per visitor, plus a daily cap across all visitors."""

    def __init__(self, per_visitor_hour: int, total_day: int) -> None:
        self.per_visitor_hour = per_visitor_hour
        self.total_day = total_day
        self._visitors: dict[str, deque[float]] = {}
        self._total: deque[float] = deque()

    def check(self, visitor: str) -> str | None:
        """Record a request, or return the reason it is refused."""
        now = time.monotonic()
        while self._total and self._total[0] <= now - 86_400:
            self._total.popleft()
        if len(self._total) >= self.total_day:
            return "The chat has reached its limit for today."
        if len(self._visitors) > 5_000:
            self._visitors = {k: v for k, v in self._visitors.items() if v and v[-1] > now - 3_600}
        hits = self._visitors.setdefault(visitor, deque())
        while hits and hits[0] <= now - 3_600:
            hits.popleft()
        if len(hits) >= self.per_visitor_hour:
            return "You've reached the hourly message limit."
        hits.append(now)
        self._total.append(now)
        return None


@dataclass
class Chat:
    session: AgentSession = field(default_factory=AgentSession)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    turns: int = 0
    last_used: float = field(default_factory=time.monotonic)


class ChatStore:
    """History stays on the server so a visitor can't forge earlier assistant turns."""

    def __init__(self, max_chats: int = 500, ttl_seconds: int = 1_800) -> None:
        self.max_chats = max_chats
        self.ttl = ttl_seconds
        self._chats: OrderedDict[str, Chat] = OrderedDict()

    def get_or_create(self, chat_id: str | None) -> tuple[str, Chat]:
        now = time.monotonic()
        while self._chats and next(iter(self._chats.values())).last_used < now - self.ttl:
            self._chats.popitem(last=False)
        if chat_id is None or chat_id not in self._chats:
            chat_id = secrets.token_urlsafe(24)
            self._chats[chat_id] = Chat()
            if len(self._chats) > self.max_chats:
                self._chats.popitem(last=False)
        chat = self._chats[chat_id]
        chat.last_used = now
        self._chats.move_to_end(chat_id)
        return chat_id, chat
