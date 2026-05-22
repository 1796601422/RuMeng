import asyncio
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from scheduler import TaskScheduler, TaskStore, parse_time_of_day


class SchedulerTests(unittest.TestCase):
    def test_schedule_once_and_due_task(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = TaskStore(Path(temp_dir) / "tasks.db")
            task = store.schedule_once(1, "提醒我喝水")

            due = store.due_tasks(datetime.now(timezone.utc) + timedelta(minutes=2))

            self.assertEqual(due[0].id, task.id)
            self.assertEqual(due[0].instruction, "提醒我喝水")

    def test_schedule_once_supports_seconds(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = TaskStore(Path(temp_dir) / "tasks.db")
            task = store.schedule_once(None, "30秒后聊天", delay_seconds=30)

            due = store.due_tasks(datetime.now(timezone.utc) + timedelta(seconds=31))

            self.assertEqual(due[0].id, task.id)

    def test_daily_time_parser(self):
        self.assertEqual(parse_time_of_day("09:30"), (9, 30))
        with self.assertRaises(ValueError):
            parse_time_of_day("25:00")

    def test_scheduler_runs_due_task(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = TaskStore(Path(temp_dir) / "tasks.db")
            task = store.schedule_once(1, "say hi")
            past = datetime.now(timezone.utc) - timedelta(minutes=1)
            with closing(store._connect()) as conn:
                conn.execute("UPDATE tasks SET next_run_at = ? WHERE id = ?", (past.isoformat(), task.id))
                conn.commit()
            sent: list[str] = []

            async def send_text(text: str) -> None:
                sent.append(text)

            scheduler = TaskScheduler(store, lambda instruction: f"done: {instruction}", send_text)
            asyncio.run(scheduler._run_task(store.due_tasks()[0]))

            self.assertEqual(sent, ["done: say hi"])
            self.assertEqual(store.recent()[0].status, "done")


if __name__ == "__main__":
    unittest.main()
