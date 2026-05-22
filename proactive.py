import asyncio
from datetime import datetime, timedelta, timezone
from typing import Awaitable, Callable

from prompts import PROACTIVE_TOPIC_PROMPT


class ProactivePusher:
    def __init__(self, agent, memory, send_text: Callable[[str], Awaitable[None]]):
        self.agent = agent
        self.memory = memory
        self.send_text = send_text
        self.last_push_at: datetime | None = None

    async def loop(self, interval_seconds: int = 3600) -> None:
        while True:
            await asyncio.sleep(interval_seconds)
            await self.maybe_push()

    async def maybe_push(self) -> None:
        now = datetime.now(timezone.utc)
        if self.last_push_at and now - self.last_push_at < timedelta(minutes=55):
            return

        text = self._build_prompt_text()
        try:
            topic = await asyncio.to_thread(self.agent._summarize_text, PROACTIVE_TOPIC_PROMPT, text, "proactive_topic")
        except Exception as exc:
            print(f"proactive topic generation failed: {exc}")
            return

        if not topic:
            return
        await self.send_text(topic[:300])
        self.last_push_at = now

    def _build_prompt_text(self) -> str:
        memory_text = self.memory.memory_path.read_text(encoding="utf-8")
        recent_context = self.memory.recent_context_path.read_text(encoding="utf-8")
        recent_turns = self.memory.recent_turns_text(limit=10)
        return (
            f"# MEMORY.md\n{memory_text}\n\n"
            f"# RECENT_CONTEXT.md\n{recent_context}\n\n"
            f"# 最近10轮对话\n{recent_turns}"
        )
