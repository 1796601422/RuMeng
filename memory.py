from __future__ import annotations

import json
import math
import re
import sqlite3
import urllib.error
import urllib.request
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


BLOCKED_RECENT_CONTEXT_PATTERNS = [
    "无法主动推送",
    "无法主动发起对话",
    "无法主动发消息",
    "不能主动推送",
    "不能主动发起对话",
    "不能主动发消息",
    "不支持主动推送",
    "不支持主动发起对话",
    "不支持主动发送消息",
    "只能被动响应",
    "需用户主动",
    "需要用户主动",
    "无法真正主动",
]

MEMORY_MAX_CHARS = 300


def _sanitize_recent_context(summary: str) -> str:
    kept: list[str] = []
    for line in summary.splitlines():
        if _contains_blocked_capability_claim(line):
            continue
        kept.append(line)
    return "\n".join(kept)


def _contains_blocked_capability_claim(text: str) -> bool:
    return any(pattern in text for pattern in BLOCKED_RECENT_CONTEXT_PATTERNS)


def _limit_text(text: str, max_chars: int) -> str:
    normalized = text.strip()
    if len(normalized) <= max_chars:
        return normalized
    return normalized[:max_chars].rstrip()


@dataclass(frozen=True)
class Turn:
    id: int
    user: str
    assistant: str
    created_at: str


@dataclass(frozen=True)
class RetrievedMemory:
    id: int
    kind: str
    content: str
    score: float
    vector_score: float
    keyword_score: float
    keywords: list[str]
    created_at: str


class SessionStore:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with closing(self._connect()) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS turns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user TEXT NOT NULL,
                    assistant TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def save_turn(self, user: str, assistant: str) -> Turn:
        created_at = datetime.now(timezone.utc).isoformat()
        with closing(self._connect()) as conn:
            cursor = conn.execute(
                "INSERT INTO turns (user, assistant, created_at) VALUES (?, ?, ?)",
                (user, assistant, created_at),
            )
            conn.commit()
            turn_id = int(cursor.lastrowid)
        return Turn(turn_id, user, assistant, created_at)

    def recent_turns(self, limit: int) -> list[Turn]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT id, user, assistant, created_at
                FROM turns
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [self._row_to_turn(row) for row in reversed(rows)]

    def count_turns(self) -> int:
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT COUNT(*) AS count FROM turns").fetchone()
        return int(row["count"])

    def _row_to_turn(self, row: sqlite3.Row) -> Turn:
        return Turn(
            id=int(row["id"]),
            user=str(row["user"]),
            assistant=str(row["assistant"]),
            created_at=str(row["created_at"]),
        )


class EmbeddingClient:
    def __init__(self, api_key: str, base_url: str, model: str):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    def embed(self, text: str) -> list[float]:
        if not self.api_key:
            return []

        payload = {"model": self.model, "input": text}
        request = urllib.request.Request(
            url=f"{self.base_url}/embeddings",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                data = json.loads(response.read().decode("utf-8"))
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            return []

        embedding = data.get("data", [{}])[0].get("embedding", [])
        return [float(value) for value in embedding] if isinstance(embedding, list) else []


class VectorMemoryStore:
    VALID_KINDS = {"preference", "event", "rule"}

    def __init__(self, db_path: Path, embedding_client: EmbeddingClient | None = None):
        self.db_path = db_path
        self.embedding_client = embedding_client
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with closing(self._connect()) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    kind TEXT NOT NULL,
                    content TEXT NOT NULL,
                    keywords TEXT NOT NULL DEFAULT '[]',
                    embedding TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_memory2_kind ON memories(kind)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_memory2_content ON memories(content)")
            conn.commit()

    def save(self, kind: str, content: str, keywords: list[str] | None = None) -> list[RetrievedMemory]:
        normalized_kind = kind if kind in self.VALID_KINDS else "event"
        chunks = self._chunk_memory(content)
        saved: list[RetrievedMemory] = []
        for chunk in chunks:
            saved.append(self._save_chunk(normalized_kind, chunk, keywords or []))
        return saved

    def search(self, query: str, limit: int = 3) -> list[RetrievedMemory]:
        terms = self._query_terms(query)
        query_embedding = self.embedding_client.embed(query) if self.embedding_client else []

        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT id, kind, content, keywords, embedding, created_at
                FROM memories
                ORDER BY id DESC
                """
            ).fetchall()

        scored: list[RetrievedMemory] = []
        for row in rows:
            content = str(row["content"])
            keywords = self._loads_list(row["keywords"])
            embedding = self._loads_vector(row["embedding"])
            keyword_score = self._keyword_score(terms, content, keywords)
            vector_score = self._cosine_similarity(query_embedding, embedding) if query_embedding and embedding else 0.0
            score = vector_score + keyword_score
            if score > 0:
                scored.append(
                    RetrievedMemory(
                        id=int(row["id"]),
                        kind=str(row["kind"]),
                        content=content,
                        score=score,
                        vector_score=vector_score,
                        keyword_score=keyword_score,
                        keywords=keywords,
                        created_at=str(row["created_at"]),
                    )
                )

        return sorted(scored, key=lambda item: item.score, reverse=True)[:limit]

    def list(self, limit: int = 20) -> list[RetrievedMemory]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT id, kind, content, keywords, created_at
                FROM memories
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            RetrievedMemory(
                id=int(row["id"]),
                kind=str(row["kind"]),
                content=str(row["content"]),
                score=0.0,
                vector_score=0.0,
                keyword_score=0.0,
                keywords=self._loads_list(row["keywords"]),
                created_at=str(row["created_at"]),
            )
            for row in rows
        ]

    def delete(self, memory_id: int) -> bool:
        with closing(self._connect()) as conn:
            cursor = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            conn.commit()
            return cursor.rowcount > 0

    def _save_chunk(self, kind: str, content: str, keywords: list[str]) -> RetrievedMemory:
        normalized = content.strip()
        if not normalized:
            raise ValueError("memory content cannot be empty")

        embedding = self.embedding_client.embed(normalized) if self.embedding_client else []
        created_at = datetime.now(timezone.utc).isoformat()
        with closing(self._connect()) as conn:
            cursor = conn.execute(
                """
                INSERT INTO memories (kind, content, keywords, embedding, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    kind,
                    normalized,
                    json.dumps(keywords, ensure_ascii=False),
                    json.dumps(embedding),
                    created_at,
                ),
            )
            conn.commit()
            memory_id = int(cursor.lastrowid)
        return RetrievedMemory(memory_id, kind, normalized, 0.0, 0.0, 0.0, keywords, created_at)

    def _chunk_memory(self, content: str, max_chars: int = 220) -> list[str]:
        text = re.sub(r"\s+", " ", content.strip())
        if len(text) <= max_chars:
            return [text] if text else []
        chunks: list[str] = []
        current = ""
        for sentence in re.split(r"(?<=[。！？.!?])\s*", text):
            if not sentence:
                continue
            if len(current) + len(sentence) <= max_chars:
                current += sentence
            else:
                if current:
                    chunks.append(current)
                current = sentence
        if current:
            chunks.append(current)
        return chunks

    def _query_terms(self, query: str) -> list[str]:
        terms: list[str] = []
        for token in re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]+", query.lower()):
            if re.fullmatch(r"[\u4e00-\u9fff]+", token) and len(token) > 2:
                terms.extend(token[index : index + 2] for index in range(len(token) - 1))
            else:
                terms.append(token)
        return list(dict.fromkeys(term for term in terms if term.strip()))

    def _keyword_score(self, terms: list[str], content: str, keywords: list[str]) -> float:
        haystack = f"{content} {' '.join(keywords)}".lower()
        return sum(0.25 for term in terms if term.lower() in haystack)

    def _cosine_similarity(self, left: list[float], right: list[float]) -> float:
        if len(left) != len(right) or not left:
            return 0.0
        dot = sum(a * b for a, b in zip(left, right))
        left_norm = math.sqrt(sum(a * a for a in left))
        right_norm = math.sqrt(sum(b * b for b in right))
        if not left_norm or not right_norm:
            return 0.0
        return dot / (left_norm * right_norm)

    def _loads_list(self, value: str) -> list[str]:
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return []
        return [str(item) for item in parsed] if isinstance(parsed, list) else []

    def _loads_vector(self, value: str) -> list[float]:
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return []
        return [float(item) for item in parsed] if isinstance(parsed, list) else []


class MemorySystem:
    def __init__(
        self,
        session_store: SessionStore,
        vector_store: VectorMemoryStore,
        memory_path: Path,
        recent_context_path: Path,
        pending_path: Path,
        self_path: Path,
    ):
        self.sessions = session_store
        self.vector = vector_store
        self.memory_path = memory_path
        self.recent_context_path = recent_context_path
        self.pending_path = pending_path
        self.self_path = self_path
        self._ensure_text_files()

    def build_context_frame(
        self,
        query: str,
        tool_names: list[str],
        external_tool_index: str = "",
    ) -> str:
        retrieved = [
            item for item in self.vector.search(query, limit=3)
            if item.score >= 0.75
        ]
        retrieved_text = "\n".join(
            f"- [{item.kind}] {item.content} (vector={item.vector_score:.3f}, keyword={item.keyword_score:.3f})"
            for item in retrieved
        )
        tools_text = "\n".join(f"- {name}" for name in tool_names)
        external_tools_text = external_tool_index.strip() or "- no external MCP tools"
        return (
            "# SELF\n"
            f"{self.self_path.read_text(encoding='utf-8').strip()}\n\n"
            "# MEMORY.md\n"
            f"{self.memory_path.read_text(encoding='utf-8').strip()}\n\n"
            "# memory2.db hits\n"
            f"{retrieved_text or '- 无命中'}\n\n"
            "# RECENT_CONTEXT.md\n"
            f"{self.recent_context_path.read_text(encoding='utf-8').strip()}\n\n"
            "# external MCP tool index\n"
            f"{external_tools_text}\n\n"
            "# tools\n"
            f"{tools_text or '- 无工具'}"
        )

    def recent_history_messages(self, limit_turns: int = 10) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = []
        for turn in self.sessions.recent_turns(limit_turns):
            if _contains_blocked_capability_claim(turn.assistant):
                continue
            messages.append({"role": "user", "content": turn.user})
            messages.append({"role": "assistant", "content": turn.assistant})
        return messages

    def save_turn(self, user: str, assistant: str) -> Turn:
        return self.sessions.save_turn(user, assistant)

    def list(self, limit: int = 20) -> list[RetrievedMemory]:
        return self.vector.list(limit)

    def delete(self, memory_id: int) -> bool:
        return self.vector.delete(memory_id)

    def save(self, content: str, tags: list[str] | None = None) -> list[RetrievedMemory]:
        return self.vector.save("event", content, tags or [])

    def update_recent_context(self, summary: str) -> None:
        self.recent_context_path.write_text(_sanitize_recent_context(summary).strip() + "\n", encoding="utf-8")

    def append_pending(self, summary: str) -> None:
        current = self.pending_path.read_text(encoding="utf-8").strip()
        next_value = f"{current}\n\n{summary.strip()}".strip()
        self.pending_path.write_text(next_value + "\n", encoding="utf-8")

    def pending_needs_flush(self, min_chars: int = 500) -> bool:
        return len(self.pending_path.read_text(encoding="utf-8").strip()) >= min_chars

    def flush_pending_to_memory(self, memory_text: str) -> None:
        self.memory_path.write_text(_limit_text(memory_text.strip(), MEMORY_MAX_CHARS) + "\n", encoding="utf-8")
        self.pending_path.write_text("", encoding="utf-8")

    def turn_count(self) -> int:
        return self.sessions.count_turns()

    def recent_turns_text(self, limit: int) -> str:
        parts: list[str] = []
        for turn in self.sessions.recent_turns(limit):
            parts.append(f"用户：{turn.user}\n助手：{turn.assistant}")
        return "\n\n".join(parts)

    def _ensure_text_files(self) -> None:
        for path in (self.memory_path, self.recent_context_path, self.pending_path, self.self_path):
            path.parent.mkdir(parents=True, exist_ok=True)
        if not self.memory_path.exists():
            self.memory_path.write_text("# 用户长期画像\n\n暂无。\n", encoding="utf-8")
        if not self.recent_context_path.exists():
            self.recent_context_path.write_text("# 最近上下文摘要\n\n暂无。\n", encoding="utf-8")
        if not self.pending_path.exists():
            self.pending_path.write_text("", encoding="utf-8")
        if not self.self_path.exists():
            self.self_path.write_text(
                "# Agent 自我认知\n\n"
                "- 我是一个本地情感陪伴与工具调用 Agent。\n"
                "- 我可以在项目目录内读写文件、执行受限 shell，并调用已配置的 MCP 工具。\n"
                "- 我不替代专业心理咨询、医疗、法律或紧急服务。\n"
                "- 我会谨慎保存长期记忆，优先保存稳定偏好、历史事件和流程规则。\n",
                encoding="utf-8",
            )
