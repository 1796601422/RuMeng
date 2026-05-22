import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from agent import EmotionalAgent, ModelError
from config import Config
from memory import EmbeddingClient, MemorySystem, SessionStore, VectorMemoryStore
from mcp_client import MCPTool
from tools import ToolRegistry


class FakeEmbeddingClient(EmbeddingClient):
    def __init__(self):
        pass

    def embed(self, text: str) -> list[float]:
        return [1.0, 0.0] if "CLI" in text else [0.0, 1.0]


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


def make_config(root: Path) -> Config:
    return Config(
        project_root=root,
        api_key="fake-key",
        base_url="http://example.test/v1",
        model="fake-model",
        thinking_type="disabled",
        timezone="Asia/Shanghai",
        embedding_api_key="fake-embedding-key",
        embedding_base_url="http://example.test/v1",
        embedding_model="fake-embedding-model",
        mcp_config_path=root / "mcp_servers.json",
        sessions_db_path=root / "sessions.db",
        memory2_db_path=root / "memory2.db",
        metrics_db_path=root / "metrics.db",
        tasks_db_path=root / "tasks.db",
        memory_md_path=root / "MEMORY.md",
        recent_context_path=root / "RECENT_CONTEXT.md",
        pending_path=root / "PENDING.md",
        self_md_path=root / "SELF.md",
    )


def make_memory(root: Path) -> MemorySystem:
    return MemorySystem(
        SessionStore(root / "sessions.db"),
        VectorMemoryStore(root / "memory2.db", FakeEmbeddingClient()),
        root / "MEMORY.md",
        root / "RECENT_CONTEXT.md",
        root / "PENDING.md",
        root / "SELF.md",
    )


class FakeAgent(EmotionalAgent):
    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.workflow_step_prompts: list[str] = []
        self.memory_consolidation_inputs: list[str] = []

    def _chat_completion(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        purpose: str = "chat",
    ) -> dict[str, Any]:
        if purpose == "task_classify":
            user_text = str(messages[-1]["content"])
            task_type = "complex_task" if "complex" in user_text else "simple_tool"
            return self._message(f'{{"task_type": "{task_type}", "reason": "test"}}')
        if purpose == "workflow_plan":
            user_text = str(messages[-1]["content"])
            if "bad plan" in user_text:
                return self._message(
                    '{"goal": "bad", "steps": [{"title": "one", "instruction": "one"}, {"title": "two", "instruction": "two"}]}'
                )
            return self._message(
                f'{{"goal": "handle complex task {user_text}", "steps": ['
                '{"id": "step_1", "title": "inspect", "instruction": "inspect context"},'
                '{"id": "step_2", "title": "change", "instruction": "make change"},'
                '{"id": "step_3", "title": "verify", "instruction": "verify result"}'
                "]}"
            )
        if purpose.startswith("workflow_step_"):
            if purpose.endswith("_status"):
                prompt_text = "\n".join(str(message["content"]) for message in messages)
                if "bad step" in prompt_text:
                    return self._message("still not json")
                return self._message('{"status": "done", "summary": "status finalized", "blocker": ""}')
            prompt_text = "\n".join(str(message["content"]) for message in messages)
            self.workflow_step_prompts.append(prompt_text)
            if "endless tool" in prompt_text:
                return {
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": f"call_{len(self.workflow_step_prompts)}",
                                        "type": "function",
                                        "function": {
                                            "name": "list_files",
                                            "arguments": '{"path": "."}',
                                        },
                                    }
                                ],
                            }
                        }
                    ]
                }
            if "bad step" in prompt_text:
                return self._message("not json")
            if "needs status" in prompt_text:
                return self._message("step finished in plain text")
            if "blocked complex" in prompt_text and "step_2 - change" in prompt_text:
                return self._message('{"status": "blocked", "summary": "change blocked", "blocker": "missing input"}')
            step_id = "step_1" if "step_1 - inspect" in prompt_text else "step_2" if "step_2 - change" in prompt_text else "step_3"
            return self._message(f'{{"status": "done", "summary": "{step_id} done", "blocker": ""}}')
        if purpose == "workflow_final":
            final_prompt = "\n".join(str(message["content"]) for message in messages)
            if "status finalized" in final_prompt:
                return self._message("workflow final reply status finalized")
            return self._message("workflow final reply")
        if tools and "create file" in messages[-1]["content"]:
            return {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {
                                        "name": "write_file",
                                        "arguments": '{"path": "hello.txt", "content": "hi"}',
                                    },
                                }
                            ],
                        }
                    }
                ]
            }
        if tools:
            return self._message("I remember your preference.")
        if purpose == "structured_memory_extract":
            return self._message(
                '{"memories": [{"kind": "preference", "content": "user likes data dashboards", "keywords": ["dashboard"]}]}'
            )
        if purpose == "memory_consolidation":
            self.memory_consolidation_inputs.append(str(messages[-1]["content"]))
            return self._message("- user likes compact memory")
        return self._message("summary")

    def _message(self, content: str) -> dict[str, Any]:
        return {"choices": [{"message": {"role": "assistant", "content": content}}]}


class AgentIntegrationTests(unittest.TestCase):
    def test_agent_can_call_file_tool_and_save_session(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            memory = make_memory(root)
            tools = ToolRegistry(root)
            agent = FakeAgent(make_config(root), memory, tools)

            reply = agent.chat("please create file")

            self.assertEqual(reply, "I remember your preference.")
            self.assertEqual((root / "hello.txt").read_text(encoding="utf-8"), "hi")
            self.assertEqual(memory.turn_count(), 1)

    def test_context_includes_memory2_hit_recent_history_and_schedule_rule(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            memory = make_memory(root)
            memory.vector.save("preference", "user likes CLI tools", ["CLI"])
            memory.save_turn("old user", "old assistant")
            tools = ToolRegistry(root)
            agent = FakeAgent(make_config(root), memory, tools)

            messages = agent._build_messages("CLI")
            all_text = "\n".join(str(message["content"]) for message in messages)

            self.assertIn("old user", all_text)
            self.assertIn("user likes CLI tools", all_text)
            self.assertIn("schedule_once", all_text)

    def test_context_includes_external_mcp_tool_index(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            memory = make_memory(root)
            tools = ToolRegistry(root, mcp=FakeMCP())
            agent = FakeAgent(make_config(root), memory, tools)

            messages = agent._build_messages("echo something")
            all_text = "\n".join(str(message["content"]) for message in messages)

            self.assertIn("# external MCP tool index", all_text)
            self.assertIn("mcp_fake_echo [fake]: Echo text.", all_text)

    def test_complex_task_runs_plan_steps_and_saves_session(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            memory = make_memory(root)
            tools = ToolRegistry(root)
            agent = FakeAgent(make_config(root), memory, tools)

            reply = agent.chat("please handle complex task")

            self.assertIn("任务规划：", reply)
            self.assertIn("1. inspect - inspect context", reply)
            self.assertIn("2. change - make change", reply)
            self.assertIn("3. verify - verify result", reply)
            self.assertIn("workflow final reply", reply)
            self.assertEqual(memory.turn_count(), 1)
            self.assertEqual(len(agent.workflow_step_prompts), 3)
            self.assertIn("总目标：handle complex task", agent.workflow_step_prompts[0])
            self.assertIn("当前步骤：step_1 - inspect", agent.workflow_step_prompts[0])
            self.assertIn("当前步骤：step_3 - verify", agent.workflow_step_prompts[2])

    def test_explicit_complex_task_request_bypasses_model_router(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            memory = make_memory(root)
            tools = ToolRegistry(root)
            agent = FakeAgent(make_config(root), memory, tools)

            reply = agent.chat("请处理这个请求，走复杂任务路径")

            self.assertIn("workflow final reply", reply)
            self.assertEqual(len(agent.workflow_step_prompts), 3)

    def test_complex_task_stops_when_step_is_blocked(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            memory = make_memory(root)
            tools = ToolRegistry(root)
            agent = FakeAgent(make_config(root), memory, tools)

            reply = agent.chat("please handle blocked complex task")

            self.assertIn("任务规划：", reply)
            self.assertIn("1. inspect - inspect context", reply)
            self.assertIn("卡住了", reply)
            self.assertIn("missing input", reply)
            self.assertIn("step_1 done", reply)
            self.assertEqual(len(agent.workflow_step_prompts), 2)

    def test_complex_task_rejects_invalid_plan_size(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            memory = make_memory(root)
            tools = ToolRegistry(root)
            agent = FakeAgent(make_config(root), memory, tools)

            with self.assertRaises(ModelError):
                agent.chat("please handle bad plan complex task")

    def test_complex_task_blocks_on_invalid_step_json(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            memory = make_memory(root)
            tools = ToolRegistry(root)
            agent = FakeAgent(make_config(root), memory, tools)

            reply = agent.chat("please handle bad step complex task")

            self.assertIn("卡住了", reply)
            self.assertIn("步骤状态 JSON 解析失败", reply)

    def test_complex_task_finalizes_plain_text_step_with_status_call(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            memory = make_memory(root)
            tools = ToolRegistry(root)
            agent = FakeAgent(make_config(root), memory, tools)

            reply = agent.chat("please handle needs status complex task")

            self.assertIn("workflow final reply", reply)
            self.assertIn("status finalized", reply)

    def test_complex_task_blocks_when_tool_loop_limit_is_reached(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            memory = make_memory(root)
            tools = ToolRegistry(root)
            agent = FakeAgent(make_config(root), memory, tools)

            reply = agent.chat("please handle endless tool complex task")

            self.assertIn("卡住了", reply)
            self.assertIn("工具调用轮数超过 5 轮", reply)

    def test_structured_memory_extracts_every_five_turns(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            memory = make_memory(root)
            tools = ToolRegistry(root)
            agent = FakeAgent(make_config(root), memory, tools)

            for index in range(4):
                agent.chat(f"normal chat {index}")
            self.assertEqual(memory.list(), [])

            agent.chat("normal chat 4")

            stored = memory.list()
            self.assertEqual(len(stored), 1)
            self.assertEqual(stored[0].kind, "preference")
            self.assertIn("dashboard", stored[0].keywords)

    def test_memory_consolidation_receives_current_memory_and_pending(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            memory = make_memory(root)
            memory.memory_path.write_text("- existing preference\n", encoding="utf-8")
            memory.pending_path.write_text("pending detail " * 60, encoding="utf-8")
            tools = ToolRegistry(root)
            agent = FakeAgent(make_config(root), memory, tools)

            agent.chat("normal chat")

            self.assertEqual(len(agent.memory_consolidation_inputs), 1)
            consolidation_input = agent.memory_consolidation_inputs[0]
            self.assertIn("# CURRENT_MEMORY.md", consolidation_input)
            self.assertIn("- existing preference", consolidation_input)
            self.assertIn("# PENDING.md", consolidation_input)
            self.assertIn("pending detail", consolidation_input)
            self.assertEqual(memory.memory_path.read_text(encoding="utf-8").strip(), "- user likes compact memory")
            self.assertEqual(memory.pending_path.read_text(encoding="utf-8"), "")


if __name__ == "__main__":
    unittest.main()
