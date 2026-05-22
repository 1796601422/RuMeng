import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    project_root: Path
    api_key: str
    base_url: str
    model: str
    thinking_type: str
    timezone: str
    embedding_api_key: str
    embedding_base_url: str
    embedding_model: str
    mcp_config_path: Path
    sessions_db_path: Path
    memory2_db_path: Path
    metrics_db_path: Path
    tasks_db_path: Path
    memory_md_path: Path
    recent_context_path: Path
    pending_path: Path
    self_md_path: Path


def load_config(project_root: Path | None = None) -> Config:
    root = (project_root or Path.cwd()).resolve()
    env_values = _load_dotenv(root / ".env")
    return Config(
        project_root=root,
        api_key=_env("OPENAI_API_KEY", env_values, ""),
        base_url=_env("OPENAI_BASE_URL", env_values, "https://api.deepseek.com/v1"),
        model=_env("OPENAI_MODEL", env_values, "deepseek-v4-flash"),
        thinking_type=_env("OPENAI_THINKING_TYPE", env_values, "disabled"),
        timezone=_env("AGENT_TIMEZONE", env_values, "Asia/Shanghai"),
        embedding_api_key=_env("ALIBABA_EMBEDDING_API_KEY", env_values, ""),
        embedding_base_url=_env(
            "ALIBABA_EMBEDDING_BASE_URL",
            env_values,
            "https://dashscope.aliyuncs.com/compatible-mode/v1",
        ),
        embedding_model=_env("ALIBABA_EMBEDDING_MODEL", env_values, "text-embedding-v4"),
        mcp_config_path=root / "mcp_servers.json",
        sessions_db_path=root / "data" / "sessions.db",
        memory2_db_path=root / "data" / "memory2.db",
        metrics_db_path=root / "data" / "metrics.db",
        tasks_db_path=root / "data" / "tasks.db",
        memory_md_path=root / "MEMORY.md",
        recent_context_path=root / "RECENT_CONTEXT.md",
        pending_path=root / "PENDING.md",
        self_md_path=root / "SELF.md",
    )


def _env(name: str, env_values: dict[str, str], default: str) -> str:
    return os.getenv(name) or env_values.get(name) or default


def _load_dotenv(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}

    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values
