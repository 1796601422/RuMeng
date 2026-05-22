import tempfile
import unittest
import subprocess
from pathlib import Path
from typing import Any
from unittest.mock import patch

from mcp_client import MCPTool
from tools import ToolRegistry
from scheduler import TaskStore


class FakeMCP:
    def __init__(self):
        self.tools = {
            "mcp_fake_echo": MCPTool(
                public_name="mcp_fake_echo",
                server_name="fake",
                original_name="echo",
                description="Echo text.",
                input_schema={
                    "type": "object",
                    "properties": {"text": {"type": "string"}},
                    "required": ["text"],
                },
            )
        }

    def schemas(self) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.public_name,
                    "description": f"[MCP:{tool.server_name}] {tool.description}",
                    "parameters": tool.input_schema,
                },
            }
            for tool in self.tools.values()
        ]


class ToolRegistryTests(unittest.TestCase):
    def test_read_file_reads_project_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "note.txt").write_text("hello", encoding="utf-8")
            tools = ToolRegistry(root)

            result = tools.read_file("note.txt")

            self.assertTrue(result["ok"])
            self.assertEqual(result["content"], "hello")

    def test_write_file_rejects_outside_project_root(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "root"
            root.mkdir()
            outside = Path(temp_dir) / "outside.txt"
            tools = ToolRegistry(root)

            result = tools.run("write_file", {"path": str(outside), "content": "nope"})

            self.assertFalse(result["ok"])
            self.assertIn("outside project root", result["error"])

    def test_edit_file_reports_missing_old_text(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "note.txt").write_text("hello", encoding="utf-8")
            tools = ToolRegistry(root)

            result = tools.edit_file("note.txt", "missing", "new")

            self.assertFalse(result["ok"])
            self.assertIn("old_text was not found", result["error"])

    def test_shell_runs_simple_command(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tools = ToolRegistry(Path(temp_dir))

            result = tools.shell("python --version")

            self.assertTrue(result["ok"])
            self.assertEqual(result["returncode"], 0)

    def test_shell_rejects_dangerous_command(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tools = ToolRegistry(Path(temp_dir))

            result = tools.run("shell", {"command": "rm -rf ."})

            self.assertFalse(result["ok"])
            self.assertIn("blocked", result["error"])

    def test_shell_rejects_windows_date_command_that_can_block(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tools = ToolRegistry(Path(temp_dir))

            result = tools.run("shell", {"command": "date '+%Y-%m-%d %H:%M:%S'"})

            self.assertFalse(result["ok"])
            self.assertIn("Get-Date", result["error"])

    def test_shell_timeout_returns_tool_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tools = ToolRegistry(Path(temp_dir))

            with patch("tools.subprocess.run", side_effect=subprocess.TimeoutExpired("slow", 30)):
                result = tools.run("shell", {"command": "python slow.py"})

            self.assertFalse(result["ok"])
            self.assertIn("timed out", result["error"])

    def test_schedule_once_tool_creates_task(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            tasks = TaskStore(root / "tasks.db")
            tools = ToolRegistry(root, tasks=tasks)

            result = tools.run("schedule_once", {"delay_seconds": 30, "instruction": "提醒我"})

            self.assertTrue(result["ok"])
            self.assertEqual(tasks.recent()[0].instruction, "提醒我")


    def test_mcp_tool_names_are_indexed_before_full_schema_is_enabled(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tools = ToolRegistry(Path(temp_dir), mcp=FakeMCP())

            schema_names = [schema["function"]["name"] for schema in tools.schemas()]
            index_text = tools.mcp_tool_index_text()

            self.assertIn("search_tools", schema_names)
            self.assertNotIn("mcp_fake_echo", schema_names)
            self.assertIn("mcp_fake_echo [fake]: Echo text.", index_text)

    def test_search_tools_enables_matching_mcp_full_schema(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tools = ToolRegistry(Path(temp_dir), mcp=FakeMCP())

            result = tools.search_tools("echo")
            schema_names = [schema["function"]["name"] for schema in tools.schemas()]

            self.assertTrue(result["ok"])
            self.assertIn("mcp_fake_echo", schema_names)


if __name__ == "__main__":
    unittest.main()
