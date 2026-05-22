import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from config import Config
from memory import MemorySystem
from metrics import MetricsStore
from prompts import (
    MEMORY_CONSOLIDATION_PROMPT,
    PENDING_SUMMARY_PROMPT,
    RECENT_CONTEXT_SUMMARY_PROMPT,
    STRUCTURED_MEMORY_EXTRACTION_PROMPT,
    SYSTEM_PROMPT,
)
from tools import ToolRegistry
from workflow import ROUTER_PROMPT, WorkflowEngine, WorkflowError


class ModelError(RuntimeError):
    pass


EXPLICIT_COMPLEX_TASK_PHRASES = (
    "走复杂任务路径",
    "用复杂任务",
    "按复杂任务执行",
    "复杂任务路径",
    "complex_task",
)


class EmotionalAgent:
    def __init__(
        self,
        config: Config,
        memory: MemorySystem,
        tools: ToolRegistry,
        metrics: MetricsStore | None = None,
    ):
        self.config = config
        self.memory = memory
        self.tools = tools
        self.metrics = metrics
        self._active_turn_id: int | None = None

    def chat(self, user_input: str) -> str:
        self._active_turn_id = self.memory.turn_count() + 1
        try:
            classification = self._classify_task(user_input)
            if classification.get("task_type") == "complex_task":
                final_content = self._run_complex_task(user_input)
            else:
                final_content = self._run_normal_chat(user_input)
            self.memory.save_turn(user_input, final_content)
            self._maintain_memory()
            return final_content
        finally:
            self._active_turn_id = None

    def _classify_task(self, user_input: str) -> dict[str, Any]:
        if self._user_requested_complex_task(user_input):
            return {
                "task_type": "complex_task",
                "reason": "user explicitly requested complex task workflow",
            }
        response = self._chat_completion(
            [
                {"role": "system", "content": ROUTER_PROMPT},
                {"role": "user", "content": user_input},
            ],
            purpose="task_classify",
        )
        try:
            return self._parse_json_object(str(response["choices"][0]["message"].get("content") or ""))
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ModelError(f"task classification failed: {exc}") from exc

    def _user_requested_complex_task(self, user_input: str) -> bool:
        return any(phrase in user_input for phrase in EXPLICIT_COMPLEX_TASK_PHRASES)

    def _run_normal_chat(self, user_input: str) -> str:
        messages = self._build_messages(user_input)
        assistant_message = self._run_tool_loop(messages, "chat", "tool_followup")
        return (assistant_message.get("content") or "").strip()

    def _run_complex_task(self, user_input: str) -> str:
        engine = WorkflowEngine(
            build_messages=self._build_messages,
            chat_completion=self._chat_completion,
            tools=self.tools,
            parse_json_object=self._parse_json_object,
        )
        try:
            return engine.run(user_input)
        except WorkflowError as exc:
            raise ModelError(str(exc)) from exc

    def _run_tool_loop(
        self,
        messages: list[dict[str, Any]],
        purpose: str,
        followup_purpose: str,
    ) -> dict[str, Any]:
        response = self._chat_completion(messages, tools=self.tools.schemas(), purpose=purpose)
        assistant_message = response["choices"][0]["message"]
        messages.append(assistant_message)

        for _ in range(5):
            tool_calls = assistant_message.get("tool_calls") or []
            if not tool_calls:
                break

            for tool_call in tool_calls:
                function = tool_call.get("function", {})
                name = function.get("name", "")
                arguments = self._parse_json_object(function.get("arguments", "{}"))
                result = self.tools.run(name, arguments)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.get("id"),
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )

            response = self._chat_completion(messages, tools=self.tools.schemas(), purpose=followup_purpose)
            assistant_message = response["choices"][0]["message"]
            messages.append(assistant_message)
        return assistant_message

    def _build_messages(self, user_input: str) -> list[dict[str, Any]]:
        tool_names = [schema["function"]["name"] for schema in self.tools.schemas()]
        context_frame = self.memory.build_context_frame(
            user_input,
            tool_names,
            self.tools.mcp_tool_index_text(),
        )
        now = datetime.now(ZoneInfo(self.config.timezone))
        time_context = (
            f"当前时间：{now.strftime('%Y-%m-%d %H:%M:%S %Z')}\n"
            f"当前时区：{self.config.timezone}\n"
            "定时任务规则：如果用户提出未来执行、延迟执行、每日重复、提醒、主动推送或到点执行的请求，"
            "必须先调用 schedule_once 或 schedule_daily 工具创建任务；只有工具返回成功后，才能告诉用户已创建。"
        )
        return [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "system", "content": time_context},
            {"role": "system", "content": f"当前用户请求，优先级最高：{user_input}"},
            {"role": "system", "content": f"结构化上下文注入：\n\n{context_frame}"},
            *self.memory.recent_history_messages(limit_turns=5),
            {"role": "user", "content": user_input},
        ]

    def _maintain_memory(self) -> None:
        recent_15 = self.memory.recent_turns_text(limit=15)
        if not recent_15:
            return

        recent_summary = self._summarize_text(RECENT_CONTEXT_SUMMARY_PROMPT, recent_15, "recent_context_summary")
        if recent_summary:
            self.memory.update_recent_context(recent_summary)

        pending_summary = self._summarize_text(
            PENDING_SUMMARY_PROMPT,
            self.memory.recent_turns_text(limit=1),
            "pending_summary",
        )
        if pending_summary:
            self.memory.append_pending(pending_summary)

        turn_count = self.memory.turn_count()
        if turn_count and turn_count % 5 == 0:
            self._extract_structured_memories(self.memory.recent_turns_text(limit=5))

        if self.memory.pending_needs_flush(min_chars=500):
            memory_source = (
                "# CURRENT_MEMORY.md\n"
                f"{self.memory.memory_path.read_text(encoding='utf-8').strip()}\n\n"
                "# PENDING.md\n"
                f"{self.memory.pending_path.read_text(encoding='utf-8').strip()}"
            )
            memory_update = self._summarize_text(
                MEMORY_CONSOLIDATION_PROMPT,
                memory_source,
                "memory_consolidation",
            )
            if memory_update:
                self.memory.flush_pending_to_memory(memory_update)

    def _extract_structured_memories(self, conversation_text: str) -> None:
        messages = [
            {"role": "system", "content": STRUCTURED_MEMORY_EXTRACTION_PROMPT},
            {"role": "user", "content": conversation_text},
        ]
        try:
            response = self._chat_completion(messages, purpose="structured_memory_extract")
            content = response["choices"][0]["message"].get("content", "{}")
            payload = self._parse_json_object(content)
        except (ModelError, KeyError, IndexError, TypeError, ValueError):
            return

        memories = payload.get("memories", [])
        if not isinstance(memories, list):
            return
        for item in memories:
            if not isinstance(item, dict):
                continue
            content = str(item.get("content", "")).strip()
            kind = str(item.get("kind", "event"))
            keywords = item.get("keywords", [])
            if content:
                self.memory.vector.save(kind, content, keywords if isinstance(keywords, list) else [])

    def _summarize_text(self, prompt: str, text: str, purpose: str) -> str:
        try:
            response = self._chat_completion(
                [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": text},
                ],
                purpose=purpose,
            )
            return str(response["choices"][0]["message"].get("content", "")).strip()
        except (ModelError, KeyError, IndexError, TypeError):
            return ""

    def _chat_completion(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        purpose: str = "chat",
    ) -> dict[str, Any]:
        if not self.config.api_key:
            raise ModelError("OPENAI_API_KEY is not set")

        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "temperature": 0.7,
            "thinking": {"type": self.config.thinking_type},
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        request = urllib.request.Request(
            url=f"{self.config.base_url.rstrip('/')}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.config.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                data = json.loads(response.read().decode("utf-8"))
                self._record_metric(data, purpose, int((time.perf_counter() - start) * 1000))
                return data
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise ModelError(f"model request failed: {exc.code} {body}") from exc
        except urllib.error.URLError as exc:
            raise ModelError(f"model request failed: {exc.reason}") from exc

    def _record_metric(self, response: dict[str, Any], purpose: str, latency_ms: int) -> None:
        if not self.metrics:
            return
        usage = response.get("usage")
        if not isinstance(usage, dict):
            usage = {}
        self.metrics.record(
            turn_id=self._active_turn_id,
            purpose=purpose,
            model=self.config.model,
            usage=usage,
            latency_ms=latency_ms,
        )

    def _parse_json_object(self, value: str) -> dict[str, Any]:
        cleaned = value.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)
        parsed = json.loads(cleaned)
        if not isinstance(parsed, dict):
            raise ValueError("expected a JSON object")
        return parsed
