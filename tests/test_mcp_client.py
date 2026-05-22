import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from mcp_client import MCPManager, MCPServerConfig, MCPStdioClient, MCPTool


class SlowMCPClient:
    def __init__(self):
        self.stopped = False

    def call_tool(self, name, arguments):
        time.sleep(1)
        return {"content": []}

    def stop(self):
        self.stopped = True


class MCPManagerTests(unittest.TestCase):
    def test_loads_and_calls_stdio_mcp_tool(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            config_path = root / "mcp_servers.json"
            server_path = Path(__file__).parent / "fake_mcp_server.py"
            config_path.write_text(
                json.dumps(
                    {
                        "servers": {
                            "fake": {
                                "command": sys.executable,
                                "args": [str(server_path)],
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            manager = MCPManager(config_path, root)

            try:
                manager.load()
                schemas = manager.schemas()
                result = manager.run("mcp_fake_echo", {"text": "hello"})
            finally:
                manager.stop()

            self.assertEqual(schemas[0]["function"]["name"], "mcp_fake_echo")
            self.assertTrue(result["ok"])
            self.assertEqual(result["result"]["content"][0]["text"], "hello")

    def test_tool_timeout_returns_error_and_stops_client(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = MCPManager(Path(temp_dir) / "mcp_servers.json", Path(temp_dir))
            client = SlowMCPClient()
            manager.clients["slow"] = client
            manager.tools["mcp_slow_wait"] = MCPTool(
                public_name="mcp_slow_wait",
                server_name="slow",
                original_name="wait",
                description="Wait.",
                input_schema={},
            )

            result = manager.run("mcp_slow_wait", {}, timeout_seconds=0)

            self.assertFalse(result["ok"])
            self.assertIn("timed out", result["error"])
            self.assertTrue(client.stopped)

    def test_stdio_client_is_started_before_tool_call(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            manager = MCPManager(root / "mcp_servers.json", root)
            client = MCPStdioClient(MCPServerConfig("fake", sys.executable, [], {}), root)
            manager.clients["fake"] = client
            manager.tools["mcp_fake_echo"] = MCPTool(
                public_name="mcp_fake_echo",
                server_name="fake",
                original_name="echo",
                description="Echo.",
                input_schema={},
            )

            with patch.object(client, "start") as start, patch.object(
                client,
                "call_tool",
                return_value={"content": [{"text": "hello"}]},
            ):
                result = manager.run("mcp_fake_echo", {})

            start.assert_called_once_with()
            self.assertTrue(result["ok"])


if __name__ == "__main__":
    unittest.main()
