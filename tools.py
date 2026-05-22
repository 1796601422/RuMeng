import os
import subprocess
from pathlib import Path
from typing import Any

from mcp_client import MCPManager
from safety import SafetyError, resolve_project_path, validate_shell_command
from scheduler import TaskStore


class ToolRegistry:
    def __init__(self, project_root: Path, mcp: MCPManager | None = None, tasks: TaskStore | None = None):
        self.project_root = project_root.resolve()
        self.mcp = mcp
        self.tasks = tasks
        self._enabled_mcp_tools: set[str] = set()

    def schemas(self) -> list[dict[str, Any]]:
        schemas = self.core_schemas()
        if self.mcp:
            schemas.append(self._search_tools_schema())
            schemas.extend(self.mcp_schemas_for(self._enabled_mcp_tools))
        return schemas

    def core_schemas(self) -> list[dict[str, Any]]:
        local_schemas = [
            {
                "type": "function",
                "function": {
                    "name": "read_file",
                    "description": "读取当前项目目录内的文本文件。",
                    "parameters": {
                        "type": "object",
                        "properties": {"path": {"type": "string"}},
                        "required": ["path"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "write_file",
                    "description": "写入或覆盖当前项目目录内的文本文件。",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string"},
                            "content": {"type": "string"},
                        },
                        "required": ["path", "content"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "edit_file",
                    "description": "在当前项目目录内的文本文件中执行一次精确文本替换。",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string"},
                            "old_text": {"type": "string"},
                            "new_text": {"type": "string"},
                        },
                        "required": ["path", "old_text", "new_text"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "list_files",
                    "description": "列出当前项目目录内某个目录的文件。",
                    "parameters": {
                        "type": "object",
                        "properties": {"path": {"type": "string", "default": "."}},
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "shell",
                    "description": "在当前项目根目录执行受限 shell 命令。",
                    "parameters": {
                        "type": "object",
                        "properties": {"command": {"type": "string"}},
                        "required": ["command"],
                    },
                },
            },
        ]
        if self.tasks:
            local_schemas.extend(
                [
                    {
                        "type": "function",
                        "function": {
                            "name": "schedule_once",
                            "description": (
                                "创建一次性定时任务。用于用户要求在未来某个相对时间执行任何任务，"
                                "例如 100 秒后提醒、3 分钟后主动聊天、2 小时后运行检查。"
                            ),
                            "parameters": {
                                "type": "object",
                                "properties": {
                                    "delay_minutes": {
                                        "type": "number",
                                        "minimum": 0,
                                        "description": "延迟分钟数；如果用户给的是秒数，优先使用 delay_seconds。",
                                    },
                                    "delay_seconds": {
                                        "type": "number",
                                        "minimum": 1,
                                        "description": "延迟秒数，例如用户说 100 秒后时传 100。",
                                    },
                                    "instruction": {
                                        "type": "string",
                                        "description": "到点后要执行的具体任务内容，保留用户真实意图。",
                                    },
                                },
                                "required": ["instruction"],
                            },
                        },
                    },
                    {
                        "type": "function",
                        "function": {
                            "name": "schedule_daily",
                            "description": "创建每日定时任务。time_of_day 使用 24 小时制 HH:MM。",
                            "parameters": {
                                "type": "object",
                                "properties": {
                                    "time_of_day": {
                                        "type": "string",
                                        "description": "每天执行的本地时间，格式 HH:MM。",
                                    },
                                    "instruction": {
                                        "type": "string",
                                        "description": "每天到点后要执行的具体任务内容，保留用户真实意图。",
                                    },
                                },
                                "required": ["time_of_day", "instruction"],
                            },
                        },
                    },
                ]
            )
        return local_schemas

    def mcp_tool_index(self) -> list[dict[str, str]]:
        if not self.mcp:
            return []
        return [
            {
                "name": tool.public_name,
                "server": tool.server_name,
                "description": tool.description,
            }
            for tool in self.mcp.tools.values()
        ]

    def mcp_tool_index_text(self) -> str:
        items = self.mcp_tool_index()
        if not items:
            return ""
        return "\n".join(
            f"- {item['name']} [{item['server']}]: {item['description'] or 'No description'}"
            for item in items
        )

    def mcp_schemas_for(self, names: set[str]) -> list[dict[str, Any]]:
        if not self.mcp:
            return []
        return [
            schema
            for schema in self.mcp.schemas()
            if schema.get("function", {}).get("name") in names
        ]

    def run(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        try:
            if name == "search_tools":
                return self.search_tools(str(arguments.get("query", "")), int(arguments.get("limit", 5)))
            if name.startswith("mcp_") and self.mcp:
                return self.mcp.run(name, arguments)
            if name == "read_file":
                return self.read_file(str(arguments["path"]))
            if name == "write_file":
                return self.write_file(str(arguments["path"]), str(arguments["content"]))
            if name == "edit_file":
                return self.edit_file(
                    str(arguments["path"]),
                    str(arguments["old_text"]),
                    str(arguments["new_text"]),
                )
            if name == "list_files":
                return self.list_files(str(arguments.get("path", ".")))
            if name == "shell":
                return self.shell(str(arguments["command"]))
            if name == "schedule_once" and self.tasks:
                task = self.tasks.schedule_once(
                    arguments.get("delay_minutes"),
                    str(arguments["instruction"]),
                    arguments.get("delay_seconds"),
                )
                return {"ok": True, "task_id": task.id, "next_run_at": task.next_run_at}
            if name == "schedule_daily" and self.tasks:
                task = self.tasks.schedule_daily(str(arguments["time_of_day"]), str(arguments["instruction"]))
                return {"ok": True, "task_id": task.id, "next_run_at": task.next_run_at}
            return {"ok": False, "error": f"unknown tool: {name}"}
        except (KeyError, SafetyError, OSError, UnicodeDecodeError, ValueError) as exc:
            return {"ok": False, "error": str(exc)}

    def search_tools(self, query: str, limit: int = 5) -> dict[str, Any]:
        query_terms = [term.lower() for term in query.split() if term.strip()]
        if not query_terms and query:
            query_terms = [query.lower()]
        scored: list[tuple[int, dict[str, str]]] = []
        for item in self.mcp_tool_index():
            haystack = f"{item['name']} {item['server']} {item['description']}".lower()
            score = sum(1 for term in query_terms if term in haystack)
            if score:
                scored.append((score, item))
        if not scored:
            scored = [(0, item) for item in self.mcp_tool_index()[:limit]]
        results = [item for _, item in sorted(scored, key=lambda pair: pair[0], reverse=True)[:limit]]
        self._enabled_mcp_tools.update(item["name"] for item in results)
        return {"ok": True, "tools": results}

    def read_file(self, path: str) -> dict[str, Any]:
        target = resolve_project_path(self.project_root, path)
        if not target.is_file():
            return {"ok": False, "error": f"file not found: {path}"}
        return {"ok": True, "path": str(target), "content": target.read_text(encoding="utf-8")}

    def write_file(self, path: str, content: str) -> dict[str, Any]:
        target = resolve_project_path(self.project_root, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return {"ok": True, "path": str(target), "bytes": len(content.encode("utf-8"))}

    def edit_file(self, path: str, old_text: str, new_text: str) -> dict[str, Any]:
        target = resolve_project_path(self.project_root, path)
        if not target.is_file():
            return {"ok": False, "error": f"file not found: {path}"}
        content = target.read_text(encoding="utf-8")
        if old_text not in content:
            return {"ok": False, "error": "old_text was not found in file"}
        target.write_text(content.replace(old_text, new_text, 1), encoding="utf-8")
        return {"ok": True, "path": str(target), "replacements": 1}

    def list_files(self, path: str = ".") -> dict[str, Any]:
        target = resolve_project_path(self.project_root, path)
        if not target.is_dir():
            return {"ok": False, "error": f"directory not found: {path}"}
        entries = [
            {"name": child.name, "type": "directory" if child.is_dir() else "file"}
            for child in sorted(target.iterdir(), key=lambda item: item.name.lower())
        ]
        return {"ok": True, "path": str(target), "entries": entries}

    def shell(self, command: str) -> dict[str, Any]:
        safe_command = validate_shell_command(command)
        env = os.environ.copy()
        env.setdefault("PYTHONIOENCODING", "utf-8")
        try:
            result = subprocess.run(
                safe_command,
                cwd=self.project_root,
                shell=True,
                text=True,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                timeout=30,
            )
        except subprocess.TimeoutExpired as exc:
            return {
                "ok": False,
                "returncode": None,
                "stdout": (exc.stdout or "")[-4000:] if isinstance(exc.stdout, str) else "",
                "stderr": (exc.stderr or "")[-4000:] if isinstance(exc.stderr, str) else "",
                "error": f"shell command timed out after {exc.timeout} seconds: {safe_command}",
            }
        return {
            "ok": result.returncode == 0,
            "returncode": result.returncode,
            "stdout": (result.stdout or "")[-4000:],
            "stderr": (result.stderr or "")[-4000:],
        }

    def _search_tools_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "search_tools",
                "description": (
                    "搜索当前未完整暴露的 MCP 外部工具。需要高铁、新闻、热点等外部能力时，"
                    "先调用本工具查找可用工具；返回的工具会在下一轮获得完整 schema。"
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "要搜索的外部能力，例如 高铁票、12306、新闻、热点。"},
                        "limit": {"type": "integer", "minimum": 1, "maximum": 10, "default": 5},
                    },
                    "required": ["query"],
                },
            },
        }
