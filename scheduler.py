import asyncio
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Awaitable, Callable
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class ScheduledTask:
    id: int
    type: str
    status: str
    instruction: str
    next_run_at: str
    time_of_day: str | None
    result: str | None
    created_at: str


class TaskStore:
    def __init__(self, db_path: Path, timezone_name: str = "Asia/Shanghai"):
        self.db_path = db_path
        self.timezone_name = timezone_name
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with closing(self._connect()) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    instruction TEXT NOT NULL,
                    next_run_at TEXT NOT NULL,
                    time_of_day TEXT,
                    result TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tasks_next_run_at ON tasks(next_run_at)")
            conn.commit()

    def schedule_once(
        self,
        delay_minutes: int | float | None,
        instruction: str,
        delay_seconds: int | float | None = None,
    ) -> ScheduledTask:
        if delay_seconds is not None:
            delay = max(1, int(float(delay_seconds)))
            run_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
        else:
            delay = max(1, int(float(delay_minutes or 1)))
            run_at = datetime.now(timezone.utc) + timedelta(minutes=delay)
        return self._insert("once", instruction, run_at.isoformat(), None)

    def schedule_daily(self, time_of_day: str, instruction: str) -> ScheduledTask:
        hour, minute = parse_time_of_day(time_of_day)
        local_tz = ZoneInfo(self.timezone_name)
        now = datetime.now(local_tz)
        run_at = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if run_at <= now:
            run_at += timedelta(days=1)
        return self._insert("daily", instruction, run_at.astimezone(timezone.utc).isoformat(), f"{hour:02d}:{minute:02d}")

    def due_tasks(self, now: datetime | None = None) -> list[ScheduledTask]:
        current = (now or datetime.now(timezone.utc)).isoformat()
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT id, type, status, instruction, next_run_at, time_of_day, result, created_at
                FROM tasks
                WHERE status = 'pending' AND next_run_at <= ?
                ORDER BY next_run_at ASC
                """,
                (current,),
            ).fetchall()
        return [self._row_to_task(row) for row in rows]

    def mark_running(self, task_id: int) -> None:
        self._set_status(task_id, "running")

    def complete(self, task: ScheduledTask, result: str) -> None:
        with closing(self._connect()) as conn:
            if task.type == "daily" and task.time_of_day:
                hour, minute = parse_time_of_day(task.time_of_day)
                local_tz = ZoneInfo(self.timezone_name)
                now = datetime.now(local_tz)
                next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
                if next_run <= now:
                    next_run += timedelta(days=1)
                conn.execute(
                    "UPDATE tasks SET status = 'pending', result = ?, next_run_at = ? WHERE id = ?",
                    (result, next_run.astimezone(timezone.utc).isoformat(), task.id),
                )
            else:
                conn.execute(
                    "UPDATE tasks SET status = 'done', result = ? WHERE id = ?",
                    (result, task.id),
                )
            conn.commit()

    def fail(self, task_id: int, error: str) -> None:
        with closing(self._connect()) as conn:
            conn.execute(
                "UPDATE tasks SET status = 'failed', result = ? WHERE id = ?",
                (error, task_id),
            )
            conn.commit()

    def recent(self, limit: int = 50) -> list[ScheduledTask]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT id, type, status, instruction, next_run_at, time_of_day, result, created_at
                FROM tasks
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [self._row_to_task(row) for row in rows]

    def _insert(self, task_type: str, instruction: str, next_run_at: str, time_of_day: str | None) -> ScheduledTask:
        created_at = datetime.now(timezone.utc).isoformat()
        with closing(self._connect()) as conn:
            cursor = conn.execute(
                """
                INSERT INTO tasks (type, status, instruction, next_run_at, time_of_day, created_at)
                VALUES (?, 'pending', ?, ?, ?, ?)
                """,
                (task_type, instruction.strip(), next_run_at, time_of_day, created_at),
            )
            conn.commit()
            task_id = int(cursor.lastrowid)
        return ScheduledTask(task_id, task_type, "pending", instruction.strip(), next_run_at, time_of_day, None, created_at)

    def _set_status(self, task_id: int, status: str) -> None:
        with closing(self._connect()) as conn:
            conn.execute("UPDATE tasks SET status = ? WHERE id = ?", (status, task_id))
            conn.commit()

    def _row_to_task(self, row: sqlite3.Row) -> ScheduledTask:
        return ScheduledTask(
            id=int(row["id"]),
            type=str(row["type"]),
            status=str(row["status"]),
            instruction=str(row["instruction"]),
            next_run_at=str(row["next_run_at"]),
            time_of_day=str(row["time_of_day"]) if row["time_of_day"] else None,
            result=str(row["result"]) if row["result"] else None,
            created_at=str(row["created_at"]),
        )


class TaskScheduler:
    def __init__(
        self,
        store: TaskStore,
        run_instruction: Callable[[str], str],
        send_text: Callable[[str], Awaitable[None]],
    ):
        self.store = store
        self.run_instruction = run_instruction
        self.send_text = send_text

    async def loop(self, interval_seconds: int = 10) -> None:
        while True:
            for task in self.store.due_tasks():
                await self._run_task(task)
            await asyncio.sleep(interval_seconds)

    async def _run_task(self, task: ScheduledTask) -> None:
        self.store.mark_running(task.id)
        try:
            result = await asyncio.to_thread(self.run_instruction, task.instruction)
            self.store.complete(task, result)
            await self.send_text(result)
        except Exception as exc:
            self.store.fail(task.id, str(exc))
            await self.send_text(f"定时任务失败：{exc}")


def parse_time_of_day(value: str) -> tuple[int, int]:
    parts = value.strip().split(":")
    if len(parts) != 2:
        raise ValueError("time_of_day must be HH:MM")
    hour = int(parts[0])
    minute = int(parts[1])
    if not 0 <= hour <= 23 or not 0 <= minute <= 59:
        raise ValueError("time_of_day must be HH:MM")
    return hour, minute
