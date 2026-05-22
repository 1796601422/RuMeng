import json
import os
import re
import subprocess
import queue
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class MCPError(RuntimeError):
    pass


@dataclass(frozen=True)
class MCPServerConfig:
    name: str
    command: str
    args: list[str]
    env: dict[str, str]
    cwd: str | None = None


@dataclass(frozen=True)
class MCPTool:
    public_name: str
    server_name: str
    original_name: str
    description: str
    input_schema: dict[str, Any]


class MCPStdioClient:
    def __init__(self, config: MCPServerConfig, project_root: Path):
        self.config = config
        self.project_root = project_root.resolve()
        self.process: subprocess.Popen[str] | None = None
        self._next_id = 1
        self._lock = threading.Lock()

    def start(self) -> None:
        if self.process:
            return

        cwd = self.project_root if self.config.cwd is None else (self.project_root / self.config.cwd).resolve()
        env = os.environ.copy()
        env.update(self.config.env)
        try:
            self.process = subprocess.Popen(
                [self.config.command, *self.config.args],
                cwd=cwd,
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        except OSError as exc:
            raise MCPError(f"failed to start MCP server {self.config.name}: {exc}") from exc
        self._request(
            "initialize",
            {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "emotional-agent", "version": "0.1.0"},
            },
        )
        self._notify("notifications/initialized", {})

    def list_tools(self) -> list[MCPTool]:
        result = self._request("tools/list", {})
        tools = result.get("tools", [])
        if not isinstance(tools, list):
            raise MCPError(f"MCP server {self.config.name} returned invalid tools/list result")

        parsed_tools: list[MCPTool] = []
        for item in tools:
            if not isinstance(item, dict) or not item.get("name"):
                continue
            original_name = str(item["name"])
            parsed_tools.append(
                MCPTool(
                    public_name=self._public_tool_name(original_name),
                    server_name=self.config.name,
                    original_name=original_name,
                    description=str(item.get("description", "")),
                    input_schema=item.get("inputSchema") if isinstance(item.get("inputSchema"), dict) else {},
                )
            )
        return parsed_tools

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return self._request("tools/call", {"name": name, "arguments": arguments})

    def stop(self) -> None:
        if not self.process:
            return
        stdin = self.process.stdin
        stdout = self.process.stdout
        stderr = self.process.stderr
        self.process.terminate()
        try:
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=2)
        for stream in (stdin, stdout, stderr):
            if stream:
                stream.close()
        self.process = None

    def _request(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            request_id = self._next_id
            self._next_id += 1
            self._write({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params})

            while True:
                message = self._read()
                if message.get("id") != request_id:
                    continue
                if "error" in message:
                    raise MCPError(f"MCP {method} failed: {message['error']}")
                result = message.get("result", {})
                return result if isinstance(result, dict) else {}

    def _notify(self, method: str, params: dict[str, Any]) -> None:
        self._write({"jsonrpc": "2.0", "method": method, "params": params})

    def _write(self, message: dict[str, Any]) -> None:
        if not self.process or not self.process.stdin:
            raise MCPError(f"MCP server {self.config.name} is not running")
        self.process.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
        self.process.stdin.flush()

    def _read(self) -> dict[str, Any]:
        if not self.process or not self.process.stdout:
            raise MCPError(f"MCP server {self.config.name} is not running")
        line = self.process.stdout.readline()
        if not line:
            stderr = ""
            if self.process.stderr:
                stderr = self.process.stderr.read()[-1000:]
            raise MCPError(f"MCP server {self.config.name} stopped unexpectedly. {stderr}")
        message = json.loads(line)
        if not isinstance(message, dict):
            raise MCPError(f"MCP server {self.config.name} returned a non-object message")
        return message

    def _public_tool_name(self, original_name: str) -> str:
        server = re.sub(r"[^A-Za-z0-9_]+", "_", self.config.name).strip("_")
        tool = re.sub(r"[^A-Za-z0-9_]+", "_", original_name).strip("_")
        return f"mcp_{server}_{tool}"[:64]


class MCPManager:
    def __init__(self, config_path: Path, project_root: Path):
        self.config_path = config_path
        self.project_root = project_root.resolve()
        self.clients: dict[str, MCPStdioClient] = {}
        self.tools: dict[str, MCPTool] = {}

    def load(self) -> None:
        if not self.config_path.exists():
            return

        payload = json.loads(self.config_path.read_text(encoding="utf-8"))
        servers = payload.get("servers", {})
        if not isinstance(servers, dict):
            raise MCPError("mcp_servers.json must contain a servers object")

        for name, raw_config in servers.items():
            if not isinstance(raw_config, dict):
                continue
            server_config = MCPServerConfig(
                name=str(name),
                command=str(raw_config["command"]),
                args=[str(arg) for arg in raw_config.get("args", [])],
                env={str(key): str(value) for key, value in raw_config.get("env", {}).items()},
                cwd=str(raw_config["cwd"]) if raw_config.get("cwd") else None,
            )
            client = MCPStdioClient(server_config, self.project_root)
            client.start()
            self.clients[server_config.name] = client
            for tool in client.list_tools():
                self.tools[tool.public_name] = tool

    def schemas(self) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.public_name,
                    "description": f"[MCP:{tool.server_name}] {tool.description}".strip(),
                    "parameters": tool.input_schema or {"type": "object", "properties": {}},
                },
            }
            for tool in self.tools.values()
        ]

    def run(self, public_name: str, arguments: dict[str, Any], timeout_seconds: int = 20) -> dict[str, Any]:
        tool = self.tools.get(public_name)
        if not tool:
            return {"ok": False, "error": f"unknown MCP tool: {public_name}"}
        result_queue: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=1)
        client = self.clients[tool.server_name]
        if isinstance(client, MCPStdioClient):
            try:
                client.start()
            except MCPError as exc:
                return {"ok": False, "error": str(exc)}

        def call() -> None:
            try:
                result = client.call_tool(tool.original_name, arguments)
                result_queue.put({"ok": not result.get("isError", False), "result": result})
            except (MCPError, KeyError, json.JSONDecodeError) as exc:
                result_queue.put({"ok": False, "error": str(exc)})

        thread = threading.Thread(target=call, daemon=True)
        thread.start()
        thread.join(timeout=timeout_seconds)
        if thread.is_alive():
            client.stop()
            return {
                "ok": False,
                "error": f"MCP tool timed out after {timeout_seconds} seconds: {public_name}",
            }
        try:
            return result_queue.get_nowait()
        except queue.Empty:
            return {"ok": False, "error": f"MCP tool returned no result: {public_name}"}

    def stop(self) -> None:
        for client in self.clients.values():
            client.stop()
