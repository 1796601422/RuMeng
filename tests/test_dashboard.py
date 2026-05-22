import tempfile
import unittest
from pathlib import Path

from dashboard import collect_recall, collect_state
from memory import EmbeddingClient, MemorySystem, SessionStore, VectorMemoryStore
from metrics import MetricsStore
from scheduler import TaskStore


class FakeEmbeddingClient(EmbeddingClient):
    def __init__(self):
        pass

    def embed(self, text: str) -> list[float]:
        if "dashboard" in text.lower() or "面板" in text:
            return [1.0, 0.0]
        return [0.0, 1.0]


class DashboardStateTests(unittest.TestCase):
    def test_collect_state_reads_memory_files_and_databases(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            memory = MemorySystem(
                SessionStore(root / "data" / "sessions.db"),
                VectorMemoryStore(root / "data" / "memory2.db"),
                root / "MEMORY.md",
                root / "RECENT_CONTEXT.md",
                root / "PENDING.md",
                root / "SELF.md",
            )
            memory.save_turn("hello", "hi")
            memory.vector.save("preference", "用户喜欢数据面板", ["dashboard"])
            MetricsStore(root / "data" / "metrics.db").record(
                turn_id=1,
                purpose="chat",
                model="fake-model",
                usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
                latency_ms=42,
            )
            TaskStore(root / "data" / "tasks.db").schedule_once(1, "提醒我看面板")

            state = collect_state(root)

            self.assertEqual(state["stats"]["session_turns"], 1)
            self.assertEqual(state["stats"]["memory2_items"], 1)
            self.assertIn("MEMORY.md", state["files"])
            self.assertEqual(state["metrics"]["summary"]["total_tokens"], 15)
            self.assertEqual(state["tasks"]["recent"][0]["instruction"], "提醒我看面板")
            self.assertEqual(state["sessions"][0]["user"], "hello")
            self.assertEqual(state["memory2"][0]["kind"], "preference")

    def test_collect_recall_returns_ranked_memory_hits(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            store = VectorMemoryStore(root / "data" / "memory2.db", FakeEmbeddingClient())
            store.save("preference", "用户喜欢数据面板", ["dashboard"])
            store.save("event", "用户查询火车票", ["train"])

            state = collect_recall("数据面板", root)

            self.assertEqual(len(state["results"]), 1)
            self.assertEqual(state["results"][0]["kind"], "preference")
            self.assertGreater(state["results"][0]["score"], 0)
            self.assertIn("vector_score", state["results"][0])
            self.assertIn("context_eligible", state["results"][0])


if __name__ == "__main__":
    unittest.main()
