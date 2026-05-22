import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ModelCallMetric:
    id: int
    turn_id: int | None
    purpose: str
    model: str
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    cache_hit_tokens: int | None
    cache_miss_tokens: int | None
    latency_ms: int
    created_at: str


class MetricsStore:
    def __init__(self, db_path: Path):
        self.db_path = db_path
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
                CREATE TABLE IF NOT EXISTS model_calls (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    turn_id INTEGER,
                    purpose TEXT NOT NULL,
                    model TEXT NOT NULL,
                    prompt_tokens INTEGER,
                    completion_tokens INTEGER,
                    total_tokens INTEGER,
                    cache_hit_tokens INTEGER,
                    cache_miss_tokens INTEGER,
                    raw_usage_json TEXT NOT NULL,
                    latency_ms INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_model_calls_created_at ON model_calls(created_at)")
            conn.commit()

    def record(
        self,
        *,
        turn_id: int | None,
        purpose: str,
        model: str,
        usage: dict[str, Any],
        latency_ms: int,
    ) -> ModelCallMetric:
        parsed = self.parse_usage(usage)
        created_at = datetime.now(timezone.utc).isoformat()
        with closing(self._connect()) as conn:
            cursor = conn.execute(
                """
                INSERT INTO model_calls (
                    turn_id, purpose, model, prompt_tokens, completion_tokens,
                    total_tokens, cache_hit_tokens, cache_miss_tokens,
                    raw_usage_json, latency_ms, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    turn_id,
                    purpose,
                    model,
                    parsed["prompt_tokens"],
                    parsed["completion_tokens"],
                    parsed["total_tokens"],
                    parsed["cache_hit_tokens"],
                    parsed["cache_miss_tokens"],
                    json.dumps(usage, ensure_ascii=False),
                    latency_ms,
                    created_at,
                ),
            )
            conn.commit()
            metric_id = int(cursor.lastrowid)
        return ModelCallMetric(
            metric_id,
            turn_id,
            purpose,
            model,
            parsed["prompt_tokens"],
            parsed["completion_tokens"],
            parsed["total_tokens"],
            parsed["cache_hit_tokens"],
            parsed["cache_miss_tokens"],
            latency_ms,
            created_at,
        )

    def recent(self, limit: int = 50) -> list[ModelCallMetric]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT id, turn_id, purpose, model, prompt_tokens, completion_tokens,
                       total_tokens, cache_hit_tokens, cache_miss_tokens, latency_ms, created_at
                FROM model_calls
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [self._row_to_metric(row) for row in rows]

    def summary(self) -> dict[str, int | float | None]:
        with closing(self._connect()) as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS calls,
                       SUM(prompt_tokens) AS prompt_tokens,
                       SUM(completion_tokens) AS completion_tokens,
                       SUM(total_tokens) AS total_tokens,
                       SUM(cache_hit_tokens) AS cache_hit_tokens,
                       SUM(cache_miss_tokens) AS cache_miss_tokens,
                       AVG(latency_ms) AS avg_latency_ms
                FROM model_calls
                """
            ).fetchone()
        hit = _none_to_int(row["cache_hit_tokens"])
        miss = _none_to_int(row["cache_miss_tokens"])
        known_cache = hit is not None and miss is not None
        hit_rate = None
        if known_cache and (hit + miss) > 0:
            hit_rate = round(hit / (hit + miss), 4)
        return {
            "calls": int(row["calls"] or 0),
            "prompt_tokens": _none_to_int(row["prompt_tokens"]),
            "completion_tokens": _none_to_int(row["completion_tokens"]),
            "total_tokens": _none_to_int(row["total_tokens"]),
            "cache_hit_tokens": hit,
            "cache_miss_tokens": miss,
            "cache_hit_rate": hit_rate,
            "avg_latency_ms": round(float(row["avg_latency_ms"]), 1) if row["avg_latency_ms"] is not None else None,
        }

    def parse_usage(self, usage: dict[str, Any]) -> dict[str, int | None]:
        prompt = _first_int(usage, ["prompt_tokens", "input_tokens"])
        completion = _first_int(usage, ["completion_tokens", "output_tokens"])
        total = _first_int(usage, ["total_tokens"])
        hit = _first_int(usage, ["prompt_cache_hit_tokens", "cache_hit_tokens"])
        miss = _first_int(usage, ["prompt_cache_miss_tokens", "cache_miss_tokens"])

        prompt_details = usage.get("prompt_tokens_details")
        if isinstance(prompt_details, dict):
            hit = hit if hit is not None else _as_int(prompt_details.get("cached_tokens"))

        input_details = usage.get("input_token_details")
        if isinstance(input_details, dict):
            hit = hit if hit is not None else _as_int(input_details.get("cache_read"))
            miss = miss if miss is not None else _as_int(input_details.get("cache_creation"))

        return {
            "prompt_tokens": prompt,
            "completion_tokens": completion,
            "total_tokens": total,
            "cache_hit_tokens": hit,
            "cache_miss_tokens": miss,
        }

    def _row_to_metric(self, row: sqlite3.Row) -> ModelCallMetric:
        return ModelCallMetric(
            id=int(row["id"]),
            turn_id=_as_int(row["turn_id"]),
            purpose=str(row["purpose"]),
            model=str(row["model"]),
            prompt_tokens=_as_int(row["prompt_tokens"]),
            completion_tokens=_as_int(row["completion_tokens"]),
            total_tokens=_as_int(row["total_tokens"]),
            cache_hit_tokens=_as_int(row["cache_hit_tokens"]),
            cache_miss_tokens=_as_int(row["cache_miss_tokens"]),
            latency_ms=int(row["latency_ms"]),
            created_at=str(row["created_at"]),
        )


def _first_int(values: dict[str, Any], keys: list[str]) -> int | None:
    for key in keys:
        value = _as_int(values.get(key))
        if value is not None:
            return value
    return None


def _as_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _none_to_int(value: Any) -> int | None:
    return _as_int(value)
