import tempfile
import unittest
from pathlib import Path

from memory import EmbeddingClient, MemorySystem, SessionStore, VectorMemoryStore


class FakeEmbeddingClient(EmbeddingClient):
    def __init__(self):
        pass

    def embed(self, text: str) -> list[float]:
        if "cli" in text.lower() or "命令行" in text:
            return [1.0, 0.0]
        if "train" in text.lower() or "火车" in text:
            return [0.0, 1.0]
        if "low" in text.lower() or "weak" in text.lower():
            return [0.0, 1.0]
        return [0.5, 0.5]


class VectorMemoryStoreTests(unittest.TestCase):
    def test_empty_search_returns_empty_list(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = VectorMemoryStore(Path(temp_dir) / "memory2.db", FakeEmbeddingClient())

            self.assertEqual(store.search("anything"), [])

    def test_hybrid_search_returns_top_three(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = VectorMemoryStore(Path(temp_dir) / "memory2.db", FakeEmbeddingClient())
            store.save("preference", "用户喜欢 CLI 工具", ["CLI"])
            store.save("event", "用户正在查询火车票", ["火车"])
            store.save("rule", "回答前先看项目文件", ["流程"])
            store.save("event", "无关内容", ["other"])

            results = store.search("CLI 命令行", limit=3)

            self.assertLessEqual(len(results), 3)
            self.assertEqual(results[0].content, "用户喜欢 CLI 工具")

    def test_delete_removes_memory(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = VectorMemoryStore(Path(temp_dir) / "memory2.db", FakeEmbeddingClient())
            memory = store.save("preference", "用户喜欢命令行工具", ["命令行"])[0]

            self.assertTrue(store.delete(memory.id))
            self.assertEqual(store.search("命令行"), [])

    def test_context_frame_excludes_low_total_score_hits(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            memory = MemorySystem(
                SessionStore(root / "sessions.db"),
                VectorMemoryStore(root / "memory2.db", FakeEmbeddingClient()),
                root / "MEMORY.md",
                root / "RECENT_CONTEXT.md",
                root / "PENDING.md",
                root / "SELF.md",
            )
            memory.vector.save("preference", "unrelated memory content", [])

            results = memory.vector.search("weak query", limit=3)
            frame = memory.build_context_frame("weak query", [])

            self.assertGreater(len(results), 0)
            self.assertLess(results[0].score, 0.75)
            self.assertNotIn("unrelated memory content", frame)


class SessionStoreTests(unittest.TestCase):
    def test_recent_turns_are_returned_in_chronological_order(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = SessionStore(Path(temp_dir) / "sessions.db")
            store.save_turn("u1", "a1")
            store.save_turn("u2", "a2")

            turns = store.recent_turns(2)

            self.assertEqual([turn.user for turn in turns], ["u1", "u2"])


class MemorySystemTests(unittest.TestCase):
    def test_creates_markdown_files_and_context_frame(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            memory = MemorySystem(
                SessionStore(root / "sessions.db"),
                VectorMemoryStore(root / "memory2.db", FakeEmbeddingClient()),
                root / "MEMORY.md",
                root / "RECENT_CONTEXT.md",
                root / "PENDING.md",
                root / "SELF.md",
            )
            memory.vector.save("preference", "用户喜欢 CLI 工具", ["CLI"])

            frame = memory.build_context_frame("CLI", ["shell"])

            self.assertIn("MEMORY.md", frame)
            self.assertIn("用户喜欢 CLI 工具", frame)
            self.assertIn("shell", frame)

    def test_flush_pending_replaces_memory_and_caps_to_300_chars(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            memory = MemorySystem(
                SessionStore(root / "sessions.db"),
                VectorMemoryStore(root / "memory2.db", FakeEmbeddingClient()),
                root / "MEMORY.md",
                root / "RECENT_CONTEXT.md",
                root / "PENDING.md",
                root / "SELF.md",
            )
            memory.pending_path.write_text("candidate", encoding="utf-8")

            memory.flush_pending_to_memory("A" * 350)

            saved = memory.memory_path.read_text(encoding="utf-8").strip()
            self.assertEqual(len(saved), 300)
            self.assertEqual(memory.pending_path.read_text(encoding="utf-8"), "")


if __name__ == "__main__":
    unittest.main()
