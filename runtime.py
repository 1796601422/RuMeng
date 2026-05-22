from dataclasses import dataclass

from agent import EmotionalAgent
from config import Config, load_config
from mcp_client import MCPError, MCPManager
from memory import EmbeddingClient, MemorySystem, SessionStore, VectorMemoryStore
from metrics import MetricsStore
from scheduler import TaskStore
from tools import ToolRegistry


@dataclass
class AgentRuntime:
    config: Config
    memory: MemorySystem
    mcp: MCPManager
    tasks: TaskStore
    agent: EmotionalAgent

    def close(self) -> None:
        self.mcp.stop()


def create_runtime() -> AgentRuntime:
    config = load_config()
    embedding_client = EmbeddingClient(
        config.embedding_api_key,
        config.embedding_base_url,
        config.embedding_model,
    )
    memory = MemorySystem(
        session_store=SessionStore(config.sessions_db_path),
        vector_store=VectorMemoryStore(config.memory2_db_path, embedding_client),
        memory_path=config.memory_md_path,
        recent_context_path=config.recent_context_path,
        pending_path=config.pending_path,
        self_path=config.self_md_path,
    )
    mcp = MCPManager(config.mcp_config_path, config.project_root)
    try:
        mcp.load()
    except MCPError as exc:
        print(f"MCP 初始化失败：{exc}")

    tasks = TaskStore(config.tasks_db_path, config.timezone)
    tools = ToolRegistry(config.project_root, mcp, tasks)
    metrics = MetricsStore(config.metrics_db_path)
    agent = EmotionalAgent(config, memory, tools, metrics)
    return AgentRuntime(config=config, memory=memory, mcp=mcp, tasks=tasks, agent=agent)
