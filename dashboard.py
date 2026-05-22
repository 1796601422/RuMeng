import json
import sqlite3
from contextlib import closing
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from config import load_config
from memory import EmbeddingClient, VectorMemoryStore
from metrics import MetricsStore
from scheduler import TaskStore


DEFAULT_PORT = 8765


def collect_state(project_root: Path | None = None) -> dict:
    config = load_config(project_root)
    return {
        "last_updated": datetime.now().isoformat(timespec="seconds"),
        "stats": {
            "session_turns": _count_rows(config.sessions_db_path, "turns"),
            "memory2_items": _count_rows(config.memory2_db_path, "memories"),
            "model_calls": _count_rows(config.metrics_db_path, "model_calls"),
            "memory_chars": _file_len(config.memory_md_path),
            "recent_context_chars": _file_len(config.recent_context_path),
            "pending_chars": _file_len(config.pending_path),
            "self_exists": config.self_md_path.exists(),
        },
        "files": {
            "MEMORY.md": _read_text(config.memory_md_path),
            "RECENT_CONTEXT.md": _read_text(config.recent_context_path),
            "PENDING.md": _read_text(config.pending_path),
            "SELF.md": _read_text(config.self_md_path),
        },
        "sessions": _recent_sessions(config.sessions_db_path, limit=10),
        "memory2": _recent_memory2(config.memory2_db_path, limit=50),
        "metrics": _metrics_state(config.metrics_db_path),
        "tasks": _tasks_state(config.tasks_db_path),
    }


def collect_recall(query: str, project_root: Path | None = None) -> dict:
    config = load_config(project_root)
    normalized = query.strip()
    if not normalized:
        return {"query": "", "results": []}

    embedding_client = EmbeddingClient(
        config.embedding_api_key,
        config.embedding_base_url,
        config.embedding_model,
    )
    store = VectorMemoryStore(config.memory2_db_path, embedding_client)
    results = store.search(normalized, limit=3)
    return {
        "query": normalized,
        "results": [
            {
                "id": item.id,
                "kind": item.kind,
                "content": item.content,
                "score": item.score,
                "vector_score": item.vector_score,
                "keyword_score": item.keyword_score,
                "context_eligible": item.score >= 0.75,
                "keywords": item.keywords,
                "created_at": item.created_at,
                "embedding_dimensions": _memory_embedding_dimensions(config.memory2_db_path, item.id),
            }
            for item in results
        ],
    }


def _file_len(path: Path) -> int:
    if not path.exists():
        return 0
    return len(path.read_text(encoding="utf-8"))


def _read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def _count_rows(db_path: Path, table: str) -> int:
    if not db_path.exists():
        return 0
    try:
        with closing(sqlite3.connect(db_path)) as conn:
            row = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
            return int(row[0]) if row else 0
    except sqlite3.Error:
        return 0


def _recent_sessions(db_path: Path, limit: int) -> list[dict]:
    if not db_path.exists():
        return []
    try:
        with closing(sqlite3.connect(db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT id, user, assistant, created_at
                FROM turns
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
    except sqlite3.Error:
        return []
    return [
        {
            "id": int(row["id"]),
            "user": str(row["user"]),
            "assistant": str(row["assistant"]),
            "created_at": str(row["created_at"]),
        }
        for row in rows
    ]


def _recent_memory2(db_path: Path, limit: int) -> list[dict]:
    if not db_path.exists():
        return []
    try:
        with closing(sqlite3.connect(db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT id, kind, content, keywords, embedding, created_at
                FROM memories
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
    except sqlite3.Error:
        return []

    items = []
    for row in rows:
        keywords = _loads_json_list(str(row["keywords"]))
        embedding = _loads_json_list(str(row["embedding"]))
        items.append(
            {
                "id": int(row["id"]),
                "kind": str(row["kind"]),
                "content": str(row["content"]),
                "keywords": keywords,
                "embedding_dimensions": len(embedding),
                "created_at": str(row["created_at"]),
            }
        )
    return items


def _metrics_state(db_path: Path) -> dict:
    store = MetricsStore(db_path)
    return {
        "summary": store.summary(),
        "recent": [
            {
                "id": item.id,
                "turn_id": item.turn_id,
                "purpose": item.purpose,
                "model": item.model,
                "prompt_tokens": item.prompt_tokens,
                "completion_tokens": item.completion_tokens,
                "total_tokens": item.total_tokens,
                "cache_hit_tokens": item.cache_hit_tokens,
                "cache_miss_tokens": item.cache_miss_tokens,
                "latency_ms": item.latency_ms,
                "created_at": item.created_at,
            }
            for item in store.recent(limit=50)
        ],
    }


def _tasks_state(db_path: Path) -> dict:
    store = TaskStore(db_path)
    tasks = store.recent(limit=50)
    return {
        "recent": [
            {
                "id": task.id,
                "type": task.type,
                "status": task.status,
                "instruction": task.instruction,
                "next_run_at": task.next_run_at,
                "time_of_day": task.time_of_day,
                "result": task.result,
                "created_at": task.created_at,
            }
            for task in tasks
        ]
    }


def _loads_json_list(value: str) -> list:
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return []
    return parsed if isinstance(parsed, list) else []


def _memory_embedding_dimensions(db_path: Path, memory_id: int) -> int:
    if not db_path.exists():
        return 0
    try:
        with closing(sqlite3.connect(db_path)) as conn:
            row = conn.execute("SELECT embedding FROM memories WHERE id = ?", (memory_id,)).fetchone()
    except sqlite3.Error:
        return 0
    if not row:
        return 0
    return len(_loads_json_list(str(row[0])))


class DashboardHandler(BaseHTTPRequestHandler):
    project_root = Path.cwd()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/":
            self._send_html(_dashboard_html())
            return
        if path == "/api/state":
            self._send_json(collect_state(self.project_root))
            return
        if path == "/api/recall":
            query = parse_qs(parsed.query).get("query", [""])[0]
            self._send_json(collect_recall(query, self.project_root))
            return
        self.send_error(404, "Not found")

    def log_message(self, format: str, *args) -> None:
        return

    def _send_html(self, body: str) -> None:
        encoded = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def _send_json(self, payload: dict) -> None:
        encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


def run_server(port: int = DEFAULT_PORT, project_root: Path | None = None) -> None:
    DashboardHandler.project_root = (project_root or Path.cwd()).resolve()
    server = ThreadingHTTPServer(("127.0.0.1", port), DashboardHandler)
    print(f"Memory dashboard: http://127.0.0.1:{port}")
    server.serve_forever()


def _dashboard_html() -> str:
    return r"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Memory Dashboard</title>
  <style>
    :root {
      color-scheme: dark;
      --bg: #111827;
      --panel: #182235;
      --panel-2: #202c42;
      --line: #334155;
      --text: #e5e7eb;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --good: #34d399;
      --warn: #fbbf24;
      --bad: #fb7185;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--text);
      font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      font-size: 14px;
      line-height: 1.5;
    }
    header {
      position: sticky;
      top: 0;
      z-index: 10;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: 14px 20px;
      background: rgba(17, 24, 39, 0.96);
      border-bottom: 1px solid var(--line);
    }
    h1 { margin: 0; font-size: 18px; font-weight: 650; }
    h2 { margin: 0 0 10px; font-size: 15px; font-weight: 650; }
    .status { color: var(--muted); font-size: 13px; }
    main {
      display: grid;
      grid-template-columns: 220px minmax(0, 1fr);
      min-height: calc(100vh - 56px);
    }
    nav {
      border-right: 1px solid var(--line);
      padding: 16px 12px;
      background: #0f172a;
    }
    nav button {
      width: 100%;
      min-height: 40px;
      margin-bottom: 6px;
      padding: 8px 10px;
      border: 1px solid transparent;
      border-radius: 6px;
      background: transparent;
      color: var(--muted);
      text-align: left;
      cursor: pointer;
    }
    nav button.active, nav button:hover {
      color: var(--text);
      background: var(--panel);
      border-color: var(--line);
    }
    .content { padding: 18px; min-width: 0; }
    .grid {
      display: grid;
      grid-template-columns: repeat(6, minmax(140px, 1fr));
      gap: 10px;
      margin-bottom: 16px;
    }
    .metric, section {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
    }
    .metric { padding: 12px; min-height: 78px; }
    .metric .label { color: var(--muted); font-size: 12px; }
    .metric .value { margin-top: 8px; font-size: 24px; font-weight: 700; }
    .progress {
      height: 8px;
      overflow: hidden;
      border-radius: 999px;
      background: #0f172a;
      margin-top: 10px;
      border: 1px solid var(--line);
    }
    .bar { height: 100%; width: 0%; background: var(--warn); transition: width 180ms ease; }
    section { display: none; padding: 14px; }
    section.active { display: block; }
    pre {
      margin: 0;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      color: #dbeafe;
      background: #0f172a;
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 12px;
      max-height: calc(100vh - 210px);
      overflow: auto;
    }
    table { width: 100%; border-collapse: collapse; }
    th, td { padding: 10px; border-bottom: 1px solid var(--line); vertical-align: top; text-align: left; }
    th { color: var(--muted); font-size: 12px; font-weight: 600; }
    td { overflow-wrap: anywhere; }
    .pill {
      display: inline-flex;
      align-items: center;
      min-height: 24px;
      padding: 2px 8px;
      border-radius: 999px;
      background: var(--panel-2);
      border: 1px solid var(--line);
      color: var(--text);
      font-size: 12px;
    }
    .stack { display: flex; flex-wrap: wrap; gap: 6px; }
    .empty { color: var(--muted); padding: 12px; }
    .toolbar {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 112px;
      gap: 8px;
      margin-bottom: 12px;
    }
    input {
      width: 100%;
      min-height: 42px;
      padding: 8px 10px;
      border-radius: 6px;
      border: 1px solid var(--line);
      background: #0f172a;
      color: var(--text);
      font: inherit;
    }
    .action {
      min-height: 42px;
      border-radius: 6px;
      border: 1px solid #0ea5e9;
      background: #0284c7;
      color: white;
      cursor: pointer;
      font: inherit;
      font-weight: 650;
    }
    .action:disabled { opacity: 0.65; cursor: progress; }
    @media (max-width: 960px) {
      main { grid-template-columns: 1fr; }
      nav { position: sticky; top: 53px; display: flex; overflow-x: auto; border-right: 0; border-bottom: 1px solid var(--line); }
      nav button { width: auto; white-space: nowrap; margin: 0 6px 0 0; }
      .grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
  </style>
</head>
<body>
  <header>
    <h1>Memory Dashboard</h1>
    <div class="status" id="status">loading</div>
  </header>
  <main>
    <nav id="tabs">
      <button class="active" data-tab="overview">Overview</button>
      <button data-tab="sessions">Sessions</button>
      <button data-tab="recent">Recent Context</button>
      <button data-tab="pending">Pending</button>
      <button data-tab="memory">Memory</button>
      <button data-tab="memory2">Memory2</button>
      <button data-tab="recall">Recall</button>
      <button data-tab="metricsView">Metrics</button>
      <button data-tab="tasks">Tasks</button>
      <button data-tab="self">Self</button>
    </nav>
    <div class="content">
      <div class="grid" id="metrics"></div>
      <section class="active" id="overview"><h2>Overview</h2><pre id="overviewText"></pre></section>
      <section id="sessions"><h2>Sessions 最近 10 轮</h2><div id="sessionsTable"></div></section>
      <section id="recent"><h2>RECENT_CONTEXT.md</h2><pre id="recentText"></pre></section>
      <section id="pending"><h2>PENDING.md</h2><pre id="pendingText"></pre></section>
      <section id="memory"><h2>MEMORY.md</h2><pre id="memoryText"></pre></section>
      <section id="memory2"><h2>memory2.db</h2><div id="memory2Table"></div></section>
      <section id="recall">
        <h2>memory2.db Recall</h2>
        <div class="toolbar">
          <input id="recallQuery" type="search" placeholder="输入查询文本，查看 top 3 召回记忆">
          <button class="action" id="recallButton" type="button">Search</button>
        </div>
        <div id="recallTable"><div class="empty">输入查询后查看向量 + 关键词混合召回结果</div></div>
      </section>
      <section id="metricsView"><h2>Model Metrics</h2><div id="metricsSummary"></div><div id="metricsTable"></div></section>
      <section id="tasks"><h2>Scheduled Tasks</h2><div id="tasksTable"></div></section>
      <section id="self"><h2>SELF.md</h2><pre id="selfText"></pre></section>
    </div>
  </main>
  <script>
    const tabs = document.querySelectorAll('#tabs button');
    tabs.forEach(button => button.addEventListener('click', () => {
      tabs.forEach(item => item.classList.remove('active'));
      document.querySelectorAll('section').forEach(item => item.classList.remove('active'));
      button.classList.add('active');
      document.getElementById(button.dataset.tab).classList.add('active');
    }));

    function escapeHtml(value) {
      return String(value ?? '').replace(/[&<>"']/g, char => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;'
      }[char]));
    }

    function metric(label, value, extra = '') {
      return `<div class="metric"><div class="label">${label}</div><div class="value">${value}</div>${extra}</div>`;
    }

    function renderMetrics(stats) {
      const pct = Math.min(100, Math.round((stats.pending_chars / 500) * 100));
      document.getElementById('metrics').innerHTML = [
        metric('sessions turns', stats.session_turns),
        metric('memory2 items', stats.memory2_items),
        metric('MEMORY.md chars', stats.memory_chars),
        metric('RECENT_CONTEXT chars', stats.recent_context_chars),
        metric('PENDING chars', stats.pending_chars, `<div class="progress"><div class="bar" style="width:${pct}%"></div></div>`),
        metric('SELF.md', stats.self_exists ? 'OK' : 'MISS')
      ].join('');
    }

    function renderSessions(rows) {
      if (!rows.length) {
        document.getElementById('sessionsTable').innerHTML = '<div class="empty">暂无 sessions.db 记录</div>';
        return;
      }
      document.getElementById('sessionsTable').innerHTML = `<table><thead><tr><th>ID</th><th>Time</th><th>User</th><th>Assistant</th></tr></thead><tbody>${
        rows.map(row => `<tr><td>${row.id}</td><td>${escapeHtml(row.created_at)}</td><td>${escapeHtml(row.user)}</td><td>${escapeHtml(row.assistant)}</td></tr>`).join('')
      }</tbody></table>`;
    }

    function renderMemory2(rows) {
      if (!rows.length) {
        document.getElementById('memory2Table').innerHTML = '<div class="empty">暂无 memory2.db 记忆</div>';
        return;
      }
      document.getElementById('memory2Table').innerHTML = `<table><thead><tr><th>ID</th><th>Kind</th><th>Content</th><th>Keywords</th><th>Vec</th><th>Created</th></tr></thead><tbody>${
        rows.map(row => `<tr>
          <td>${row.id}</td>
          <td><span class="pill">${escapeHtml(row.kind)}</span></td>
          <td>${escapeHtml(row.content)}</td>
          <td><div class="stack">${(row.keywords || []).map(item => `<span class="pill">${escapeHtml(item)}</span>`).join('')}</div></td>
          <td>${row.embedding_dimensions}</td>
          <td>${escapeHtml(row.created_at)}</td>
        </tr>`).join('')
      }</tbody></table>`;
    }

    function renderRecall(rows) {
      if (!rows.length) {
        document.getElementById('recallTable').innerHTML = '<div class="empty">没有召回结果</div>';
        return;
      }
      document.getElementById('recallTable').innerHTML = `<table><thead><tr><th>Rank</th><th>ID</th><th>Total</th><th>Vector</th><th>Keyword</th><th>Context</th><th>Kind</th><th>Content</th><th>Keywords</th><th>Vec</th></tr></thead><tbody>${
        rows.map((row, index) => `<tr>
          <td>${index + 1}</td>
          <td>${row.id}</td>
          <td>${Number(row.score || 0).toFixed(4)}</td>
          <td>${Number(row.vector_score || 0).toFixed(4)}</td>
          <td>${Number(row.keyword_score || 0).toFixed(4)}</td>
          <td><span class="pill">${row.context_eligible ? 'IN' : 'SKIP'}</span></td>
          <td><span class="pill">${escapeHtml(row.kind)}</span></td>
          <td>${escapeHtml(row.content)}</td>
          <td><div class="stack">${(row.keywords || []).map(item => `<span class="pill">${escapeHtml(item)}</span>`).join('')}</div></td>
          <td>${row.embedding_dimensions}</td>
        </tr>`).join('')
      }</tbody></table>`;
    }

    function valueOrUnknown(value) {
      return value === null || value === undefined ? 'unknown' : value;
    }

    function renderModelMetrics(metrics) {
      const summary = metrics?.summary || {};
      document.getElementById('metricsSummary').innerHTML = `<div class="grid">
        ${metric('model calls', valueOrUnknown(summary.calls))}
        ${metric('prompt tokens', valueOrUnknown(summary.prompt_tokens))}
        ${metric('completion tokens', valueOrUnknown(summary.completion_tokens))}
        ${metric('total tokens', valueOrUnknown(summary.total_tokens))}
        ${metric('cache hit', valueOrUnknown(summary.cache_hit_tokens))}
        ${metric('cache miss', valueOrUnknown(summary.cache_miss_tokens))}
      </div>`;

      const rows = metrics?.recent || [];
      if (!rows.length) {
        document.getElementById('metricsTable').innerHTML = '<div class="empty">暂无模型调用指标</div>';
        return;
      }
      document.getElementById('metricsTable').innerHTML = `<table><thead><tr><th>ID</th><th>Turn</th><th>Purpose</th><th>Model</th><th>Prompt</th><th>Output</th><th>Total</th><th>Cache Hit</th><th>Cache Miss</th><th>Latency</th><th>Time</th></tr></thead><tbody>${
        rows.map(row => `<tr>
          <td>${row.id}</td>
          <td>${valueOrUnknown(row.turn_id)}</td>
          <td><span class="pill">${escapeHtml(row.purpose)}</span></td>
          <td>${escapeHtml(row.model)}</td>
          <td>${valueOrUnknown(row.prompt_tokens)}</td>
          <td>${valueOrUnknown(row.completion_tokens)}</td>
          <td>${valueOrUnknown(row.total_tokens)}</td>
          <td>${valueOrUnknown(row.cache_hit_tokens)}</td>
          <td>${valueOrUnknown(row.cache_miss_tokens)}</td>
          <td>${row.latency_ms} ms</td>
          <td>${escapeHtml(row.created_at)}</td>
        </tr>`).join('')
      }</tbody></table>`;
    }

    function renderTasks(tasks) {
      const rows = tasks?.recent || [];
      if (!rows.length) {
        document.getElementById('tasksTable').innerHTML = '<div class="empty">暂无定时任务</div>';
        return;
      }
      document.getElementById('tasksTable').innerHTML = `<table><thead><tr><th>ID</th><th>Type</th><th>Status</th><th>Instruction</th><th>Next Run</th><th>Daily Time</th><th>Result</th><th>Created</th></tr></thead><tbody>${
        rows.map(row => `<tr>
          <td>${row.id}</td>
          <td><span class="pill">${escapeHtml(row.type)}</span></td>
          <td><span class="pill">${escapeHtml(row.status)}</span></td>
          <td>${escapeHtml(row.instruction)}</td>
          <td>${escapeHtml(row.next_run_at)}</td>
          <td>${valueOrUnknown(row.time_of_day)}</td>
          <td>${escapeHtml(valueOrUnknown(row.result))}</td>
          <td>${escapeHtml(row.created_at)}</td>
        </tr>`).join('')
      }</tbody></table>`;
    }

    async function runRecall() {
      const input = document.getElementById('recallQuery');
      const button = document.getElementById('recallButton');
      const query = input.value.trim();
      if (!query) {
        document.getElementById('recallTable').innerHTML = '<div class="empty">请输入查询文本</div>';
        return;
      }
      button.disabled = true;
      button.textContent = 'Searching';
      try {
        const response = await fetch(`/api/recall?query=${encodeURIComponent(query)}`, { cache: 'no-store' });
        const payload = await response.json();
        renderRecall(payload.results || []);
      } catch (error) {
        document.getElementById('recallTable').innerHTML = `<div class="empty">召回失败：${escapeHtml(error.message)}</div>`;
      } finally {
        button.disabled = false;
        button.textContent = 'Search';
      }
    }

    document.getElementById('recallButton').addEventListener('click', runRecall);
    document.getElementById('recallQuery').addEventListener('keydown', event => {
      if (event.key === 'Enter') runRecall();
    });

    async function refresh() {
      try {
        const response = await fetch('/api/state', { cache: 'no-store' });
        const state = await response.json();
        renderMetrics(state.stats);
        renderSessions(state.sessions);
        renderMemory2(state.memory2);
        renderModelMetrics(state.metrics);
        renderTasks(state.tasks);
        document.getElementById('overviewText').textContent = JSON.stringify(state.stats, null, 2);
        document.getElementById('recentText').textContent = state.files['RECENT_CONTEXT.md'] || '';
        document.getElementById('pendingText').textContent = state.files['PENDING.md'] || '';
        document.getElementById('memoryText').textContent = state.files['MEMORY.md'] || '';
        document.getElementById('selfText').textContent = state.files['SELF.md'] || '';
        document.getElementById('status').textContent = `updated ${state.last_updated}`;
      } catch (error) {
        document.getElementById('status').textContent = `error: ${error.message}`;
      }
    }

    refresh();
    setInterval(refresh, 2000);
  </script>
</body>
</html>"""


if __name__ == "__main__":
    run_server()
